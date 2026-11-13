#include "papyrus/Natives.h"

#include "detect/MarkerDiscoveredDetector.h"

namespace papyrus::Natives
{
	namespace
	{
		constexpr auto kScript = "FO4AP"sv;

		// FO4AP.Log(string asMessage): write a line from a script into our log.
		// std::monostate fills the "self" slot: a global function has no object it is called on.
		void Log(std::monostate, RE::BSFixedString a_message)
		{
			REX::INFO("Papyrus: {}", a_message.c_str());
		}

		// FO4AP.GetMarkersToWatch(): the listed map markers whose check has not fired yet.
		// A std::vector comes back to Papyrus as an array.
		std::vector<RE::TESObjectREFR*> GetMarkersToWatch(std::monostate)
		{
			return detect::MarkerDiscoveredDetector::PendingMarkers();
		}

		// FO4AP.MarkerDiscovered(ObjectReference akMarker): the shim saw this marker become discovered.
		void MarkerDiscovered(std::monostate, RE::TESObjectREFR* a_marker)
		{
			detect::MarkerDiscoveredDetector::ReportDiscovered(a_marker);
		}

		bool Bind(RE::BSScript::IVirtualMachine* a_vm)
		{
			if (!a_vm) {
				return false;
			}
			a_vm->BindNativeMethod(kScript, "Log"sv, Log, true);
			a_vm->BindNativeMethod(kScript, "GetMarkersToWatch"sv, GetMarkersToWatch, true);
			a_vm->BindNativeMethod(kScript, "MarkerDiscovered"sv, MarkerDiscovered, true);
			REX::INFO("Papyrus: natives bound on script {}", kScript);
			return true;
		}
	}

	bool Register()
	{
		const auto* papyrus = F4SE::GetPapyrusInterface();
		if (!papyrus || !papyrus->Register(Bind)) {
			REX::CRITICAL("Papyrus: could not register native functions");
			return false;
		}
		return true;
	}
}
