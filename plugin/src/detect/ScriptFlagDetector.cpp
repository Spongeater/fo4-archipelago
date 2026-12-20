#include "detect/ScriptFlagDetector.h"

#include "state/CheckQueue.h"

#include <condition_variable>
#include <mutex>

namespace detect
{
	namespace
	{
		constexpr auto kPollInterval = std::chrono::seconds(2);

		struct Reading
		{
			std::optional<bool> value;    // nullopt: could not be read
			std::string         problem;  // why, when value is empty
		};

		// A plain script variable by name. Variables of parent scripts come first in the object, so a script's
		// own variables start after all of its parents'.
		const RE::BSScript::Variable* FindVariable(const RE::BSScript::Object& a_object, const char* a_name)
		{
			for (auto* type = a_object.GetTypeInfo(); type; type = type->GetParent()) {
				const auto  first = type->GetTotalNumVariables() - type->GetNumVariables();
				const auto* infos = type->GetVariableIter();
				for (std::uint32_t i = 0; i < type->GetNumVariables(); ++i) {
					if (_stricmp(infos[i].name.c_str(), a_name) == 0) {
						return &a_object.variables[first + i];
					}
				}
			}
			return nullptr;
		}

		Reading Read(const RE::TESQuest* a_quest, const std::string& a_script, const std::string& a_variable)
		{
			auto* game = RE::GameVM::GetSingleton();
			auto  vm = game ? game->GetVM() : nullptr;
			if (!vm) {
				return { std::nullopt, "no Papyrus VM" };
			}
			// The VM knows game objects by a handle, not by pointer.
			const auto& handles = vm->GetObjectHandlePolicy();
			const auto  handle = handles.GetHandleForObject(static_cast<std::uint32_t>(RE::TESQuest::FORM_ID), a_quest);
			if (handle == handles.EmptyHandle()) {
				return { std::nullopt, "the quest has no script handle" };
			}
			RE::BSTSmartPointer<RE::BSScript::Object> object;  // keeps the script object alive while we read it
			if (!vm->FindBoundObject(handle, a_script.c_str(), false, object, false) || !object) {
				return { std::nullopt, "the script is not attached" };
			}
			if (!object->IsInitialized()) {
				return { std::nullopt, "the script is not ready yet" };
			}
			const auto* variable = object->GetProperty(RE::BSFixedString(a_variable.c_str()));
			if (!variable) {
				variable = FindVariable(*object, a_variable.c_str());
			}
			if (!variable) {
				return { std::nullopt, "the script has no such property or variable" };
			}
			if (!variable->is<bool>()) {
				return { std::nullopt, "not a bool" };
			}
			return { RE::BSScript::get<bool>(*variable), {} };
		}
	}

	ScriptFlagDetector::ScriptFlagDetector(Emit a_emit) :
		Detector(std::move(a_emit))
	{}

	ScriptFlagDetector::~ScriptFlagDetector()
	{
		Stop();
	}

	bool ScriptFlagDetector::AddRow(const generated::CheckRow& a_row)
	{
		auto* dataHandler = RE::TESDataHandler::GetSingleton();
		auto* quest = dataHandler ? dataHandler->LookupForm<RE::TESQuest>(a_row.localId, a_row.plugin) : nullptr;
		if (!quest) {
			REX::WARN("Check {}: quest {}:0x{:06X} ({}) not found, skipped", a_row.key, a_row.plugin, a_row.localId, a_row.edid);
			return false;
		}
		const auto bar = a_row.text.find('|');
		if (bar == std::string_view::npos) {
			REX::WARN("Check {}: script_flag row has no script|variable, skipped", a_row.key);
			return false;
		}
		m_entries.push_back({ quest, std::string(a_row.text.substr(0, bar)), std::string(a_row.text.substr(bar + 1)), a_row.key, a_row.edid });
		return true;
	}

	void ScriptFlagDetector::Start()
	{
		if (m_thread.joinable() || m_entries.empty()) {
			return;
		}
		REX::INFO("ScriptFlag: watching {} script flags, polling every {} s", m_entries.size(), kPollInterval.count());

		// Timer thread. It never touches game data: it only posts Poll() to the game thread.
		m_thread = std::jthread([this](std::stop_token a_stop) {
			std::mutex                  mutex;
			std::condition_variable_any wake;
			while (!a_stop.stop_requested()) {
				std::unique_lock lock(mutex);
				wake.wait_for(lock, a_stop, kPollInterval, [] { return false; });  // sleep, or wake at once on Stop()
				if (a_stop.stop_requested()) {
					break;
				}
				// exchange(true) returns the old value: skip if the last poll has not run yet.
				if (m_inGame && !m_taskPending.exchange(true)) {
					F4SE::GetTaskInterface()->AddTask([this] {
						Poll();
						m_taskPending = false;
					});
				}
			}
		});
	}

	void ScriptFlagDetector::Stop()
	{
		if (m_thread.joinable()) {
			m_thread.request_stop();
			m_thread.join();
		}
	}

	void ScriptFlagDetector::Poll()
	{
		if (!m_inGame) {
			return;  // a load started after this task was posted
		}
		const bool report = m_reportNext.exchange(false);
		for (const auto& e : m_entries) {
			const bool sent = state::CheckQueue::Contains(e.key);
			if (sent && !report) {
				continue;
			}
			const auto reading = Read(e.quest, e.script, e.variable);
			if (report) {
				REX::INFO("ScriptFlag: {} {}.{} = {} ({})", e.edid, e.script, e.variable,
					reading.value ? (*reading.value ? "true" : "false") : "unreadable, " + reading.problem, e.key);
			}
			if (!sent && reading.value.value_or(false)) {
				REX::INFO("ScriptFlag: {}.{} is true ({})", e.script, e.variable, e.key);
				emit(e.key);
			}
		}
	}
}
