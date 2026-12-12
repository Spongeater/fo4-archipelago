#pragma once

#include "deliver/Handler.h"

#include <mutex>
#include <unordered_map>
#include <vector>

namespace deliver
{
	// "token_item" (the Silver Shroud costume token, the three Molecular Relay components): a stand-in item the
	// ESP asks for (a dialogue condition, a recipe component) where the base game has no item of its own to swap.
	//
	// Deliver: put the token into the inventory (announced through OwnDelivery, so it is not a pickup).
	//
	// Fallback: when the token's linked check fires (state::CheckQueue, once per save) and that check is not an
	// item in this seed (option off, or never connected), the token is given then, so the quest still works as in
	// the base game. When it is an item in this seed, only the multiworld gives it.
	class TokenItemHandler final : public Handler
	{
	public:
		[[nodiscard]] std::string_view Kind() const override { return "token_item"sv; }

		bool AddRow(const generated::ItemRow& a_row) override;
		void Deliver(const generated::ItemRow& a_row) override;
		void Update() override;
		void OnPreLoad() override;

	private:
		struct Token
		{
			std::string_view    name;
			RE::TESBoundObject* object;
			std::int32_t        count;
		};

		void OnCheck(std::string_view a_key);  // state::CheckQueue sink; any thread
		static void Give(const Token& a_token);

		std::unordered_map<std::string_view, Token>  m_byKey;   // row key -> token
		std::unordered_map<std::string_view, Token*> m_byLink;  // linked check key -> token
		bool                                         m_sinkAdded{ false };

		std::mutex                m_lock;
		std::vector<const Token*> m_toGive;  // fallback gifts, given on the next Update (game thread)
	};
}
