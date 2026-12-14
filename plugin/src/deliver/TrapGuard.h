#pragma once

// Conditions every trap waits out, on top of the Deliverer's general checks (menus, MQ102 gate):
// an open dialogue, being inside Vault 111, and Kellogg's memories (Shattered running). Settlements are allowed on purpose.
namespace deliver::TrapGuard
{
	void        OnDataReady();  // resolve the Vault 111 locations and Shattered once
	std::string WaitReason();   // empty = a trap may fire now. Game task only.
}
