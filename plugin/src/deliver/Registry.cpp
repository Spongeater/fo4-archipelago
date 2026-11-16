#include "deliver/Registry.h"

#include "deliver/TrapGuard.h"

#include <unordered_map>

namespace deliver::Registry
{
	namespace
	{
		std::vector<std::unique_ptr<Handler>> g_handlers;

		// AP item ID -> accepted row and its handler. Filled once at kGameDataReady, read-only afterwards.
		struct Entry
		{
			const generated::ItemRow* row;
			Handler*                  handler;
		};
		std::unordered_map<std::int64_t, Entry> g_entries;
		bool                                    g_ready = false;

		Handler* FindHandler(std::string_view a_kind)
		{
			for (auto& h : g_handlers) {
				if (h->Kind() == a_kind) {
					return h.get();
				}
			}
			return nullptr;
		}
	}

	void Build()
	{
		g_handlers = CreateHandlers();
		for (const auto& h : g_handlers) {
			REX::INFO("Item handler registered: {}", h->Kind());
		}
	}

	void OnDataReady()
	{
		if (g_ready) {
			return;  // kGameDataReady can repeat; rows are resolved once
		}
		g_ready = true;
		TrapGuard::OnDataReady();

		std::size_t skipped = 0;
		for (const auto& row : generated::kItems) {
			auto* handler = FindHandler(row.handler);
			if (!handler) {
				REX::WARN("Item {}: no handler for kind '{}', skipped", row.key, row.handler);
				++skipped;
			} else if (handler->AddRow(row)) {
				g_entries.emplace(row.apId, Entry{ &row, handler });
			} else {
				++skipped;  // the handler logged the reason
			}
		}
		REX::INFO("Items: {} deliverable, {} skipped, {} in table", g_entries.size(), skipped, generated::kItems.size());
	}

	const generated::ItemRow* Find(std::int64_t a_apId)
	{
		const auto it = g_entries.find(a_apId);
		return it != g_entries.end() ? it->second.row : nullptr;
	}

	std::string WaitReason(const generated::ItemRow& a_row)
	{
		const auto it = g_entries.find(a_row.apId);
		return it != g_entries.end() ? it->second.handler->WaitReason(a_row) : std::string{};
	}

	void Update()
	{
		for (auto& h : g_handlers) {
			h->Update();
		}
	}

	void OnPreLoad()
	{
		for (auto& h : g_handlers) {
			h->OnPreLoad();
		}
	}

	void Deliver(const generated::ItemRow& a_row)
	{
		const auto it = g_entries.find(a_row.apId);
		if (it != g_entries.end()) {
			it->second.handler->Deliver(a_row);
		}
	}
}
