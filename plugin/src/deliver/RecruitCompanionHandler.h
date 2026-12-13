#pragma once

#include "deliver/Handler.h"

#include <mutex>
#include <set>
#include <unordered_map>
#include <vector>

namespace deliver
{
	// "recruit_companion": the item makes the companion your current companion and brings them to you, even
	// before their own quest gets there; if they are already yours (FollowersScript's HasBeenCompanionFaction,
	// reported by the shim, or an earlier copy of their item) it gives 500 caps instead, with a notice. The item
	// is remembered in the co-save (state::Unlocks) either way.
	//
	// companion_mode "hard" (slot data, kept in state::Unlocks): a companion who is your current companion
	// without their item is dismissed again through the shim, with a message.
	//
	// The shim does the Papyrus-only parts (FollowersScript.SetCompanion / SetDogmeatCompanion / Dismiss...,
	// MoveTo); the DLL decides. Actions cross the bridge as flat ints: action, count, base form IDs...
	class RecruitCompanionHandler final : public Handler
	{
	public:
		RecruitCompanionHandler();
		~RecruitCompanionHandler() override;

		[[nodiscard]] std::string_view Kind() const override { return "recruit_companion"sv; }

		bool                      AddRow(const generated::ItemRow& a_row) override;
		[[nodiscard]] std::string WaitReason(const generated::ItemRow& a_row) const override;
		void                      Deliver(const generated::ItemRow& a_row) override;
		void OnPreLoad() override;

		static constexpr std::int32_t kRecruit = 1;  // recruit the first of the listed records that is alive
		static constexpr std::int32_t kDismiss = 2;  // dismiss the listed record

		// For the Papyrus natives (any thread).
		static void                      ReportCurrent(std::uint32_t a_baseFormID);       // current companion or Dogmeat
		static void                      ReportHasBeenCompanion(std::uint32_t a_baseFormID);
		static std::vector<std::int32_t> TakeActions();

		// MCM Summon button (any thread). An unlocked companion is recruited and brought to the player, the same
		// action as their item. Unlocked = their item arrived, or (companion_mode soft) the game has made them
		// available on its own (HasBeenCompanionFaction). Returns "" when queued, else the reason to show.
		static std::string Summon(std::string_view a_itemKey);
		// Display names of the unlocked companions, for the status text.
		static std::vector<std::string> UnlockedNames();

	private:
		struct Companion
		{
			std::string_view           name;   // item name, for logs
			std::string_view           link;   // its location key (the unlock key)
			std::vector<std::uint32_t> bases;  // its NPC records, preferred first
		};

		void Queue(std::int32_t a_action, const std::vector<std::uint32_t>& a_bases);
		bool IsUnlocked(const Companion& a_companion);

		std::unordered_map<std::string_view, Companion> m_byKey;    // item key -> companion
		std::unordered_map<std::uint32_t, const Companion*> m_byBase;  // NPC record -> companion
		RE::TESBoundObject*                             m_caps{ nullptr };

		std::mutex                 m_lock;  // everything below: natives run on the script VM's threads
		std::vector<std::int32_t>  m_actions;
		std::set<std::uint32_t>    m_hasBeen;           // records the shim reported as former companions
		std::set<std::uint32_t>    m_dismissRequested;  // hard mode: asked once until they leave
		std::atomic<bool>          m_reported{ false };  // the shim has reported since the last load

		static inline std::atomic<RecruitCompanionHandler*> s_instance{ nullptr };
	};
}
