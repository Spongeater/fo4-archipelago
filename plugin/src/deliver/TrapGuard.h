#pragma once

// Conditions every trap waits out, on top of the Deliverer's general checks (menus, MQ102 gate): an open
// dialogue, and the places in data/logic/trap_blocks.json (Vault 111, Kellogg's and DiMA's memories, ...).
// Settlements are allowed on purpose.
namespace deliver::TrapGuard
{
	void        OnDataReady();  // resolve the trap-block forms once
	std::string WaitReason();   // empty = a trap may fire now. Game task only.
}
