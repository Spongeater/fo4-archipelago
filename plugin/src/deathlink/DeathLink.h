#pragma once

#include "deathlink/Causes.h"

// DeathLink: when you die, everyone in the multiworld with DeathLink on dies too, and the other way round.
//
// Game side (this file): catches the player's death, applies amnesty (only every Nth death is sent), and
// collects the cause values the game knows (killer, location, ...). The network thread (net::Client) picks
// the template, sends the Bounce, and passes incoming deaths back through OnIncoming.
//
// Loop guard: a death caused by an incoming DeathLink is never sent and never counts toward amnesty.
// After the respawn a notice says what was sent, or who killed you and why. It is kept in memory: dying reloads
// a save, which drops every notice still waiting.
// Amnesty is counted in memory, not in the co-save: dying reloads a save, which would roll a saved count back.
namespace deathlink
{
	// A death to send: the game-side cause values and when it happened.
	struct Outgoing
	{
		Causes::Values                        values;
		std::chrono::steady_clock::time_point when;
	};

	// Slot data (network thread): DeathLink on or off, and send every a_amnesty-th death (1 = every death).
	void Configure(bool a_enabled, int a_amnesty);
	bool Enabled();

	// Game lifecycle.
	void OnDataReady();  // hook the death event, load the cause templates
	void OnPreLoad();    // a save is loading: drop a death that has not been applied yet
	void OnGameReady();  // a save or new game is ready: a new life

	// The shim's companion report (FO4AP.ReportCompanions), for {companionname}. Base form IDs, 0 = none.
	void SetCompanions(std::uint32_t a_companionBase, std::uint32_t a_dogmeatBase);

	// Network thread.
	std::optional<Outgoing>          TakeOutgoing();
	void                             ShowAfterRespawn(std::string a_text);  // a notice for when the player is back (any thread)
	void                             OnIncoming(std::string a_source, std::string a_cause);
	std::vector<Causes::Template>    Templates();

	// One line for the MCM status box.
	std::string StatusLine();
}
