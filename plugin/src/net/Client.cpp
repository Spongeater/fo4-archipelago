#include "net/Client.h"

#include "net/Status.h"

#include "core/GameInfo.h"
#include "core/Paths.h"
#include "core/Settings.h"
#include "deathlink/DeathLink.h"
#include "deliver/Inbox.h"
#include "deliver/SlotNames.h"
#include "generated/Checks.gen.h"
#include "generated/Items.gen.h"
#include "state/CheckQueue.h"
#include "state/ReceivedIndex.h"
#include "state/CoSave.h"
#include "state/SlotBinding.h"
#include "state/SlotItems.h"
#include "state/StripSet.h"
#include "state/Unlocks.h"
#include "ui/Notices.h"

// apclientpp and its dependencies are heavy and pull in <windows.h>; only this file includes them.
#include <apclient.hpp>
#include <apuuid.hpp>

#undef ERROR  // <windows.h> defines ERROR as a number, which breaks REX::ERROR

#include <condition_variable>
#include <deque>
#include <mutex>
#include <random>
#include <thread>
#include <unordered_map>

namespace net::Client
{
	namespace
	{
		constexpr auto kGame = "Fallout 4";
		constexpr int  kItemsHandling = 7;  // every item comes from the server, including our own world's
		constexpr auto kPollInterval = std::chrono::milliseconds(50);
		constexpr auto kCertStore = "Data/F4SE/Plugins/FO4Archipelago/cacert.pem";
		// The Archipelago version this client is built for, sent on Connect. apclientpp's default is its own
		// (0.6.6), so it is set here. Raise it with each Archipelago release the mod is tested on.
		const APClient::Version kApVersion{ 0, 6, 8 };

		// State shared between the game side and the network thread. Everything here is behind g_lock.
		std::mutex              g_lock;
		std::deque<std::string> g_newKeys;          // checks fired since the last send
		bool                    g_gameReady = false;  // a save or new game is loaded
		bool                    g_gameChanged = false;  // a (different) save loaded: re-verify and resend all

		std::jthread g_thread;

		// Key -> AP location ID, from the generated table. Built once, read-only afterwards.
		const std::unordered_map<std::string_view, std::int64_t>& LocationIds()
		{
			static const auto ids = [] {
				std::unordered_map<std::string_view, std::int64_t> map;
				for (const auto& row : generated::kChecks) {
					map.emplace(row.key, row.apId);
				}
				return map;
			}();
			return ids;
		}

		// apclientpp keeps every game's item names but cannot list them. This store wraps its default cache
		// (same files, same behaviour) and notes each game's item names as data packages are loaded or saved,
		// so a trap in a perk slot can borrow the name of another item from the receiving player's game.
		class ItemNameStore final : public APDataPackageStore
		{
		public:
			bool load(const std::string& a_game, const std::string& a_checksum, json& a_data) override
			{
				const bool ok = m_inner.load(a_game, a_checksum, a_data);
				if (ok) {
					Note(a_game, a_data);
				}
				return ok;
			}

			bool save(const std::string& a_game, const json& a_data) override
			{
				Note(a_game, a_data);
				return m_inner.save(a_game, a_data);
			}

			// Item names of a game that do not mention traps, sorted; empty if the game is unknown.
			[[nodiscard]] const std::vector<std::string>& NonTrapNames(const std::string& a_game) const
			{
				static const std::vector<std::string> none;
				const auto                            it = m_names.find(a_game);
				return it != m_names.end() ? it->second : none;
			}

		private:
			void Note(const std::string& a_game, const json& a_data)
			{
				if (!a_data.contains("item_name_to_id")) {
					return;
				}
				std::vector<std::string> names;
				for (const auto& [name, id] : a_data["item_name_to_id"].items()) {
					std::string lower = name;
					std::ranges::transform(lower, lower.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
					if (lower.find("trap") == std::string::npos) {
						names.push_back(name);
					}
				}
				std::ranges::sort(names);
				m_names[a_game] = std::move(names);
			}

			DefaultDataPackageStore                         m_inner;
			std::map<std::string, std::vector<std::string>> m_names;  // game -> item names without traps
		};

		// Everything below runs on the network thread only.
		class Session
		{
		public:
			Session(const core::Settings::Values& a_settings, std::string a_uuid, std::string a_certStore) :
				m_settings(a_settings),
				m_ap(a_uuid, kGame, a_settings.server, a_certStore, &m_itemNames)
			{
				m_ap.set_socket_connected_handler([] { REX::INFO("AP: socket connected"); });
				m_ap.set_socket_error_handler([](const std::string& a_err) {
					REX::WARN("AP: socket error: {}", a_err);
					Status::SetError(a_err);
				});
				m_ap.set_socket_disconnected_handler([this] {
					REX::WARN("AP: disconnected; checks are kept and resent on reconnect");
					m_verified = false;
					const bool wasUp = Status::Get() == Status::State::kConnected || Status::Get() == Status::State::kWaiting;
					// apclientpp reconnects by itself (1.5 s, doubling up to 15 s); tell the player once.
					Status::Set(Status::State::kConnecting, {},
						wasUp ? "Archipelago: connection lost, reconnecting. Checks are kept."sv : ""sv);
				});
				m_ap.set_room_info_handler([this] {
					REX::INFO("AP: room info received, connecting as slot {}", m_settings.slot);
					m_ap.ConnectSlot(m_settings.slot, m_settings.password, kItemsHandling, {}, kApVersion);
				});
				m_ap.set_slot_connected_handler([this](const nlohmann::json& a_slotData) { OnSlotConnected(a_slotData); });
				m_ap.set_slot_refused_handler([](const std::list<std::string>& a_errors) {
					std::string joined;
					for (const auto& e : a_errors) {
						joined += (joined.empty() ? "" : ", ") + e;
					}
					REX::ERROR("AP: slot refused: {}", joined);
					Status::Set(Status::State::kRefused, "Reason: " + joined,
						"Archipelago: the server refused the slot (" + joined + "). Check FO4Archipelago.ini, then Reconnect in the MCM.");
				});
				m_ap.set_items_received_handler([this](const std::list<APClient::NetworkItem>& a_items) { OnItems(a_items); });
				m_ap.set_location_info_handler([this](const std::list<APClient::NetworkItem>& a_items) { OnLocationInfo(a_items); });
				m_ap.set_bounced_handler([this](const nlohmann::json& a_packet) { OnBounced(a_packet); });
				m_ap.set_location_checked_handler([](const std::list<std::int64_t>& a_ids) {
					REX::INFO("AP: server confirmed {} location(s) checked", a_ids.size());
				});
				// Server chat and item messages. The explicit std::function picks one of several overloads.
				m_ap.set_print_json_handler(std::function<void(const APClient::PrintJSONArgs&)>(
					[this](const APClient::PrintJSONArgs& a_msg) {
						REX::INFO("AP: {}", m_ap.render_json(a_msg.data, APClient::RenderFormat::TEXT));
						if (a_msg.type == "ItemSend" && a_msg.item && a_msg.receiving) {
							OnItemSend(*a_msg.item, *a_msg.receiving);
						}
					}));
			}

			void Tick()
			{
				m_ap.poll();

				std::vector<std::string> fresh;
				bool                     gameReady = false;
				{
					std::scoped_lock lock(g_lock);
					gameReady = g_gameReady;
					if (g_gameChanged) {
						g_gameChanged = false;
						m_verified = false;
						g_newKeys.clear();  // the full resend below covers them
					}
					if (m_verified) {
						fresh.assign(g_newKeys.begin(), g_newKeys.end());
						g_newKeys.clear();
					}
				}

				if (m_ap.get_state() != APClient::State::SLOT_CONNECTED) {
					return;
				}
				if (!gameReady) {
					Status::Set(Status::State::kWaiting);
					return;
				}
				if (!m_verified) {
					if (!VerifyBinding()) {
						return;
					}
					UpdateStripSet();
					state::Unlocks::SetOption("companion_mode", m_companionMode);
					state::Unlocks::SetOption("base_game_faction", m_faction);  // warn::Kickouts reads it, offline too
					state::Unlocks::SetOption("goals", m_goals);  // warn::GoalRisks reads it, offline too
					{
						std::string goalKeys;  // "a|b", like goals: the checks the goal needs
						for (const auto& key : m_goalKeys) {
							goalKeys += (goalKeys.empty() ? "" : "|") + key;
						}
						state::Unlocks::SetOption("goal_keys", goalKeys);
					}
					WarnMissingPacks();
					ScoutSlots();
					{
						std::scoped_lock lock(g_lock);
						if (g_gameChanged || !g_gameReady) {
							return;  // another load started meanwhile; verify again next tick
						}
						m_verified = true;
						g_newKeys.clear();  // SendAll's snapshot already includes them
						deliver::Inbox::SetOpen(true);  // under g_lock, so a load cannot slip in between
					}
					REX::INFO("AP: item delivery open, {} item(s) received from the server", deliver::Inbox::Size());
					Status::Set(Status::State::kConnected, {}, "Archipelago: connected as " + m_ap.get_slot());
					SendAll();
				} else if (!fresh.empty()) {
					Send(fresh);
				}
				SendDeath();
			}

		private:
			void OnSlotConnected(const nlohmann::json& a_slotData)
			{
				REX::INFO("AP: connected as {} (player {}), seed {}", m_ap.get_slot(), m_ap.get_player_number(), m_ap.get_seed());
				m_verified = false;  // verify the save against this seed on the next tick
				m_goalSent = false;
				m_disguiseTraps = a_slotData.value("disguise_trap_names", true);
				m_companionMode = a_slotData.value("companion_mode", std::string{ "soft" });
				m_faction = a_slotData.value("base_game_faction", std::string{});
				m_goals.clear();
				if (a_slotData.contains("goals")) {
					for (const auto& goal : a_slotData["goals"].get<std::vector<std::string>>()) {
						m_goals += (m_goals.empty() ? "" : "|") + goal;
					}
				}
				// Seeds from 1.0.0 have no content_packs: they are base game only.
				m_packs = a_slotData.value("content_packs", std::vector<std::string>{ "base" });
				m_packsWarned = false;
				m_blockedSeed.clear();
				deliver::Inbox::Reset();  // the server now resends every item from index 0

				m_goalKeys.clear();
				if (a_slotData.contains("goal_keys")) {
					m_goalKeys = a_slotData["goal_keys"].get<std::vector<std::string>>();
				}
				const auto hash = a_slotData.value("data_hash", std::string{});
				if (hash != generated::kDataHash) {
					REX::WARN("AP: apworld data {} differs from this DLL's data {}; update one of them", hash, generated::kDataHash);
				}
				REX::INFO("AP: slot data: faction {}, goal checks {}", a_slotData.value("base_game_faction", std::string{ "?" }), m_goalKeys.size());

				const bool deathLink = a_slotData.value("death_link", false);
				deathlink::Configure(deathLink, a_slotData.value("death_link_amnesty", 1));
				// The server only sends DeathLink bounces to clients that carry the tag.
				m_ap.ConnectUpdate(false, 0, true, deathLink ? std::list<std::string>{ "DeathLink" } : std::list<std::string>{});
			}

			// A seed with DLC the game does not have still plays (decided for phase 9), but its checks cannot be
			// found: say so once per connection.
			void WarnMissingPacks()
			{
				if (m_packsWarned) {
					return;
				}
				m_packsWarned = true;
				for (const auto& pack : core::GameInfo::MissingPacks(m_packs)) {
					REX::WARN("AP: this seed includes {}, which is not loaded; its checks cannot be found", pack);
					ui::Notices::Push("Archipelago: this seed includes " + pack + ", which is not loaded. Its checks cannot be found.");
				}
			}

			// A Bounce from another client. DeathLink: {"time", "source", "cause"} with the tag "DeathLink".
			void OnBounced(const nlohmann::json& a_packet)
			{
				const auto tags = a_packet.value("tags", std::vector<std::string>{});
				if (std::ranges::find(tags, "DeathLink") == tags.end() || !a_packet.contains("data") || !deathlink::Enabled()) {
					return;
				}
				const auto& data = a_packet["data"];
				const auto  source = data.value("source", std::string{});
				if (source == m_ap.get_slot()) {
					return;  // our own death coming back
				}
				if (!m_verified) {
					REX::INFO("AP: DeathLink from {} ignored; this save is not verified", source);
					return;
				}
				deathlink::OnIncoming(source, data.value("cause", std::string{}));
			}

			// Send the death the game side queued, with the values only the server knows added.
			void SendDeath()
			{
				auto death = deathlink::TakeOutgoing();
				if (!death) {
					return;
				}
				if (!deathlink::Enabled() || std::chrono::steady_clock::now() - death->when > std::chrono::seconds(30)) {
					REX::INFO("DeathLink: death not sent (DeathLink off, or it waited too long for the connection)");
					deathlink::ShowAfterRespawn("DeathLink: your death was not shared.");
					return;
				}
				auto values = std::move(death->values);
				values["slotname"] = m_ap.get_slot();
				// {randomslotname} and {randomservergame} come from the same other player.
				std::vector<const APClient::NetworkPlayer*> others;
				for (const auto& player : m_ap.get_players()) {
					if (player.slot != m_ap.get_player_number()) {
						others.push_back(&player);
					}
				}
				if (!others.empty()) {
					const auto* other = others[std::uniform_int_distribution<std::size_t>(0, others.size() - 1)(m_rng)];
					values["randomslotname"] = other->alias.empty() ? other->name : other->alias;
					values["randomservergame"] = m_ap.get_player_game(other->slot);
				}
				values["lastlocation"] = m_lastSent.location;
				values["lastitem"] = m_lastSent.item;
				values["lastitemplayer"] = m_lastSent.player;
				values["lastitemgame"] = m_lastSent.game;
				values["worldlocation"] = m_worldSent.location;
				values["worlditem"] = m_worldSent.item;
				values["worldfinder"] = m_worldSent.finder;
				values["worlditemplayer"] = m_worldSent.player;
				values["worlditemgame"] = m_worldSent.game;
				values["receiveditem"] = m_receivedItem;
				values["receivedfrom"] = m_receivedFrom;
				const auto cause = deathlink::Causes::Choose(deathlink::Templates(), values, m_rng);
				// "time" is Unix seconds with fractions, as other DeathLink clients send it.
				const double now = std::chrono::duration<double>(std::chrono::system_clock::now().time_since_epoch()).count();
				m_ap.Bounce({ { "time", now }, { "source", m_ap.get_slot() }, { "cause", cause } }, {}, {}, { "DeathLink" });
				REX::INFO("DeathLink: sent \"{}\"", cause);
				deathlink::ShowAfterRespawn("DeathLink sent: " + cause);
			}

			// The server sends items in order with an index; on connect it resends all of them from 0.
			// apclientpp answers "Unknown" for names it has no data for; a DeathLink value is better left empty.
			static std::string Known(std::string a_name)
			{
				return a_name == "Unknown" ? std::string{} : a_name;
			}

			std::string PlayerName(int a_slot) const
			{
				return Known(m_ap.get_player_alias(a_slot));
			}

			// The server tells every client about every item sent in the multiworld. Kept for DeathLink causes.
			// item.player is the player who found it; a_receiving the one who gets it.
			void OnItemSend(const APClient::NetworkItem& a_item, int a_receiving)
			{
				SentItem sent{
					.location = Known(m_ap.get_location_name(a_item.location, m_ap.get_player_game(a_item.player))),
					.item = Known(m_ap.get_item_name(a_item.item, m_ap.get_player_game(a_receiving))),
					.finder = PlayerName(a_item.player),
					.player = PlayerName(a_receiving),
					.game = Known(m_ap.get_player_game(a_receiving)),
				};
				if (a_item.player == m_ap.get_player_number()) {
					m_lastSent = sent;
					// Our own items get "Received ..." from the delivery; an item for someone else only shows here.
					if (a_receiving != m_ap.get_player_number()) {
						Status::Notify(std::format("Sent {} to {} ({})", sent.item, sent.player, sent.location));
					}
				}
				m_worldSent = std::move(sent);
			}

			void OnItems(const std::list<APClient::NetworkItem>& a_items)
			{
				if (!a_items.empty()) {  // the server resends the whole list on connect, so this is known right away
					m_receivedItem = Known(m_ap.get_item_name(a_items.back().item, kGame));
					m_receivedFrom = PlayerName(a_items.back().player);
				}
				for (const auto& item : a_items) {
					deliver::Inbox::Inbound in{
						.index = static_cast<std::uint32_t>(item.index),
						.apId = item.item,
						.itemName = m_ap.get_item_name(item.item, kGame),
						.sender = m_ap.get_player_alias(item.player),
						.location = m_ap.get_location_name(item.location, m_ap.get_player_game(item.player)),
						.own = item.player == m_ap.get_player_number(),
					};
					if (!deliver::Inbox::Put(std::move(in))) {
						// An index is missing (a packet was lost). Ask the server to resend everything.
						REX::WARN("AP: item #{} arrived but only {} are known; resyncing", item.index, deliver::Inbox::Size());
						m_ap.Sync();
						return;
					}
				}
				REX::INFO("AP: received {} item(s), {} in total", a_items.size(), deliver::Inbox::Size());
			}

			// A save belongs to one seed and slot. Bind an unbound save; refuse a mismatch (debug mode: rebind).
			bool VerifyBinding()
			{
				// A save from a newer DLL: its state was not loaded, so sending or delivering would start from nothing.
				if (state::CoSave::Locked()) {
					if (Status::Get() != Status::State::kNewerSave) {
						REX::ERROR("AP: this save was made by a newer FO4 Archipelago ({}). Not sending checks or delivering items.", state::CoSave::LockReason());
						Status::Set(Status::State::kNewerSave, "This save was made by a newer version of FO4 Archipelago. Update the mod.",
							"Archipelago: this save was made by a newer version of the mod. Update it; nothing is sent or received.");
					}
					return false;
				}
				const state::SlotBinding::Binding now{ m_ap.get_seed(), m_ap.get_slot() };
				const auto                        saved = state::SlotBinding::Get();
				if (!saved) {
					state::SlotBinding::Set(now);
					REX::INFO("AP: this save is now bound to seed {} slot {}", now.seed, now.slot);
					return true;
				}
				if (saved->seed == now.seed && saved->slot == now.slot) {
					return true;
				}
				if (core::Settings::DebugMode()) {
					// Item delivery is still closed here, so resetting the index cannot race a delivery.
					REX::WARN("AP: debug mode: this save belonged to seed {} slot {}; rebinding it to seed {} slot {} and delivering items from #0 again",
						saved->seed, saved->slot, now.seed, now.slot);
					state::SlotBinding::Set(now);
					state::ReceivedIndex::Set(0);
					return true;
				}
				if (m_blockedSeed != now.seed + "/" + now.slot) {  // log once, not every tick
					m_blockedSeed = now.seed + "/" + now.slot;
					REX::ERROR("AP: this save belongs to seed {} slot {}, but the server is seed {} slot {}. Not sending checks or delivering items.",
						saved->seed, saved->slot, now.seed, now.slot);
					Status::Set(Status::State::kWrongSeed, std::format("This save belongs to slot {} of another seed.", saved->slot),
						"Archipelago: this save belongs to another seed or slot. Nothing is sent or received.");
				}
				return false;
			}

			// Ask the server what every perk-chart slot of this seed holds; the answer names the slots.
			void ScoutSlots()
			{
				const auto&             ids = LocationIds();
				const auto              missing = m_ap.get_missing_locations();
				const auto              checked = m_ap.get_checked_locations();
				std::list<std::int64_t> scout;
				for (const auto& rank : generated::kPerkRanks) {
					const auto it = ids.find(rank.key);
					if (it != ids.end() && (missing.contains(it->second) || checked.contains(it->second))) {
						scout.push_back(it->second);
					}
				}
				if (!scout.empty()) {
					m_ap.LocationScouts(scout);  // create_as_hint 0: only looks, sends no hint
					REX::INFO("AP: scouting {} perk slot(s)", scout.size());
				}
			}

			void OnLocationInfo(const std::list<APClient::NetworkItem>& a_items)
			{
				// Location ID -> key, built from the generated table (the reverse of LocationIds()).
				std::unordered_map<std::int64_t, std::string_view> keys;
				for (const auto& [key, id] : LocationIds()) {
					keys.emplace(id, key);
				}
				std::vector<state::SlotItems::Entry> entries;
				for (const auto& item : a_items) {
					const auto it = keys.find(item.location);
					if (it == keys.end()) {
						continue;
					}
					const auto& game = m_ap.get_player_game(item.player);
					auto        name = m_ap.get_item_name(item.item, game);
					if (m_disguiseTraps && (item.flags & APClient::ItemFlags::FLAG_TRAP)) {
						name = Disguise(game, it->second, name);
					}
					entries.push_back({ std::string(it->second), std::move(name), m_ap.get_player_alias(item.player), item.flags });
				}
				REX::INFO("AP: {} perk slot(s) scouted", entries.size());
				state::SlotItems::Set(std::move(entries));
				deliver::SlotNames::ApplyLater();
			}

			// Another item name of the same game, picked by the slot key so a slot keeps its disguise across reloads.
			std::string Disguise(const std::string& a_game, std::string_view a_slotKey, const std::string& a_real) const
			{
				const auto& names = m_itemNames.NonTrapNames(a_game);
				if (names.empty()) {
					REX::WARN("AP: no item names known for {}; {} keeps its real name", a_game, a_real);
					return a_real;
				}
				return names[std::hash<std::string_view>{}(a_slotKey) % names.size()];
			}

			// A collectible is an item in this seed when its location is: then its in-game bonus gets stripped.
			void UpdateStripSet()
			{
				const auto&              ids = LocationIds();
				const auto               missing = m_ap.get_missing_locations();
				const auto               checked = m_ap.get_checked_locations();
				std::vector<std::string> keys;
				for (const auto& row : generated::kItems) {
					if (row.link.empty()) {
						continue;
					}
					const auto it = ids.find(row.link);
					if (it != ids.end() && (missing.contains(it->second) || checked.contains(it->second))) {
						keys.emplace_back(row.link);
					}
				}
				const auto linked = keys.size();
				// Perk-chart slots that are locations: their real rank comes from the multiworld, not the slot.
				for (const auto& rank : generated::kPerkRanks) {
					const auto it = ids.find(rank.key);
					if (it != ids.end() && (missing.contains(it->second) || checked.contains(it->second))) {
						keys.emplace_back(rank.key);
					}
				}
				REX::INFO("AP: {} collectible(s) and story item(s) are items in this seed; {} perk slot(s) are locations",
					linked, keys.size() - linked);
				state::StripSet::Set(std::move(keys));
			}

			void SendAll()
			{
				const auto all = state::CheckQueue::Snapshot();
				REX::INFO("AP: save verified; resending {} known checks", all.size());
				Send(all);
			}

			void Send(const std::vector<std::string>& a_keys)
			{
				const auto&             ids = LocationIds();
				const auto              missing = m_ap.get_missing_locations();  // in this seed and not yet checked
				const auto              checked = m_ap.get_checked_locations();
				std::list<std::int64_t> toSend;
				std::size_t             notInSeed = 0;
				for (const auto& key : a_keys) {
					const auto it = ids.find(key);
					if (it == ids.end()) {
						REX::WARN("AP: check {} has no AP ID in this build; skipped", key);
					} else if (missing.contains(it->second)) {
						toSend.push_back(it->second);
					} else if (!checked.contains(it->second)) {
						++notInSeed;  // e.g. another faction's quest: not a location in this seed
					}
				}
				if (!toSend.empty()) {
					m_ap.LocationChecks(toSend);
					REX::INFO("AP: sent {} check(s)", toSend.size());
				}
				if (notInSeed > 0) {
					REX::INFO("AP: {} found check(s) are not locations in this seed; not sent", notInSeed);
				}
				CheckGoal();
			}

			void CheckGoal()
			{
				if (m_goalSent || m_goalKeys.empty()) {
					return;
				}
				for (const auto& key : m_goalKeys) {
					if (!state::CheckQueue::Contains(key)) {
						return;
					}
				}
				m_ap.StatusUpdate(APClient::ClientStatus::GOAL);
				m_goalSent = true;
				REX::INFO("AP: goal complete, status sent");
			}

			const core::Settings::Values& m_settings;
			ItemNameStore                 m_itemNames;  // declared before m_ap: m_ap uses it from construction on
			APClient                      m_ap;
			bool                          m_disguiseTraps{ true };  // slot data "disguise_trap_names"
			std::string                   m_companionMode{ "soft" };  // slot data "companion_mode", saved at verification
			std::string                   m_faction;                  // slot data "base_game_faction", saved at verification
			std::vector<std::string>      m_packs{ "base" };          // slot data "content_packs"
			std::string                   m_goals;                    // slot data "goals", '|'-joined, saved at verification
			bool                          m_packsWarned{ false };     // WarnMissingPacks ran for this connection
			std::vector<std::string>      m_goalKeys;
			std::string                   m_blockedSeed;
			bool                          m_verified{ false };
			bool                          m_goalSent{ false };
			std::mt19937                  m_rng{ std::random_device{}() };  // DeathLink cause and random player

			// For DeathLink causes. In memory only: the server does not replay old item messages on connect.
			struct SentItem
			{
				std::string location, item, finder, player, game;
			};
			SentItem    m_lastSent;   // the last item this slot sent
			SentItem    m_worldSent;  // the last item anyone sent
			std::string m_receivedItem;
			std::string m_receivedFrom;
		};

		void Run(std::stop_token a_stop)
		{
			const auto& settings = core::Settings::Get();

			const auto userDir = core::Paths::F4SEUserDir();
			const auto uuid = ap_get_uuid((userDir / "FO4Archipelago.uuid").string());
			const auto certStore = std::filesystem::exists(kCertStore) ? std::string(kCertStore) : std::string{};
			if (certStore.empty()) {
				REX::WARN("AP: {} missing; secure connections fall back to the Windows certificate store", kCertStore);
			}

			// Exceptions must never escape this thread: that would end the game process.
			try {
				Session session(settings, uuid, certStore);
				REX::INFO("AP: network thread started for {}", settings.server);

				std::mutex                  mutex;
				std::condition_variable_any wake;
				while (!a_stop.stop_requested()) {
					try {
						session.Tick();
					} catch (const std::exception& e) {
						REX::ERROR("AP: error in network loop: {}", e.what());
					}
					std::unique_lock lock(mutex);
					wake.wait_for(lock, a_stop, kPollInterval, [] { return false; });
				}
			} catch (const std::exception& e) {
				REX::ERROR("AP: network thread stopped: {}", e.what());
			}
		}
	}

	void Start()
	{
		const auto& settings = core::Settings::Get();
		if (settings.server.empty()) {
			REX::INFO("AP: no server configured; offline (checks are kept for later)");
			Status::Set(Status::State::kOffline);
			return;
		}
		if (settings.slot.empty()) {
			REX::ERROR("AP: sServer is set but sSlot is empty; offline");
			Status::Set(Status::State::kOffline);
			Status::SetError("sSlot is empty in FO4Archipelago.ini");
			return;
		}
		Status::Set(Status::State::kConnecting);
		Status::SetError({});
		g_thread = std::jthread(Run);
	}

	void Stop()
	{
		if (g_thread.joinable()) {
			g_thread.request_stop();
			g_thread.join();
		}
	}

	void Reconnect()
	{
		// One reconnect at a time: a second press while the first still runs is ignored.
		static std::mutex busy;
		std::unique_lock  lock(busy, std::try_to_lock);
		if (!lock.owns_lock()) {
			return;
		}
		REX::INFO("AP: reconnect requested; reloading the INI");
		Stop();
		core::Settings::Load();  // safe now: the network thread has ended
		{
			std::scoped_lock state(g_lock);
			g_gameChanged = true;  // the new session verifies the loaded save and resends every check
			deliver::Inbox::SetOpen(false);  // the INI may name another slot: no delivery until verified again
		}
		Start();
	}

	void OnCheck(std::string_view a_key)
	{
		std::scoped_lock lock(g_lock);
		g_newKeys.emplace_back(a_key);
	}

	void OnPreLoad()
	{
		std::scoped_lock lock(g_lock);
		g_gameReady = false;
		deliver::Inbox::SetOpen(false);  // no delivery until the next save is verified
	}

	void OnGameReady()
	{
		std::scoped_lock lock(g_lock);
		g_gameReady = true;
		g_gameChanged = true;
		deliver::Inbox::SetOpen(false);  // closed at once; the network thread reopens it after verifying
	}
}
