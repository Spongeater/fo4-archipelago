#pragma once

#include "detect/Detector.h"

#include <atomic>
#include <unordered_map>

namespace detect
{
	// Rule kind "marker_discovered": fires when the row's map marker (a placed REFR) is discovered.
	// CommonLibF4 does not lay out map-marker data, so the Papyrus shim polls CanFastTravelToMarker
	// (phase 4 spike B) on the markers this detector hands it, and reports the ones that turned true.
	// Polling also covers catch-up: markers found before the mod report on the first poll.
	// rule.after: some marker records start out fast-travelable (Vault 111, map flags 11). Such a row names
	// a quest that must be completed (or reach a stage) first; until then the marker is neither handed to
	// the shim nor accepted from it.
	class MarkerDiscoveredDetector final : public Detector
	{
	public:
		explicit MarkerDiscoveredDetector(Emit a_emit);
		~MarkerDiscoveredDetector() override;

		[[nodiscard]] std::string_view Kind() const override { return "marker_discovered"sv; }

		bool AddRow(const generated::CheckRow& a_row) override;
		void Start() override;
		void OnPreLoad() override { m_inGame = false; }
		void OnGameLoaded() override { m_inGame = true; }

		// For the Papyrus natives (any thread). Empty until a game is loaded.
		// Plain form IDs, not object pointers: packing a TESObjectREFR into a Papyrus ObjectReference
		// from a native crashed the VM (CreateObject null read, crash log 2026-11-13 02:44).
		static std::vector<std::uint32_t> PendingMarkerIDs();  // listed markers whose check has not fired
		static void                       ReportDiscovered(std::uint32_t a_formID);

	private:
		struct Key
		{
			std::string_view key;
			RE::TESQuest*    gate;       // rule.after quest, or nullptr
			std::int32_t     gateStage;  // -1: the quest must be completed; otherwise the stage it must reach
		};
		struct Entry
		{
			RE::TESObjectREFR* marker;
			std::vector<Key>   keys;
		};

		static bool GateOpen(const Key& a_key);
		std::unordered_map<std::uint32_t, Entry> m_byFormID;  // filled at data ready, read-only afterwards
		std::atomic<bool>                        m_inGame{ false };

		static inline std::atomic<MarkerDiscoveredDetector*> s_instance{ nullptr };  // the one registered detector
	};
}
