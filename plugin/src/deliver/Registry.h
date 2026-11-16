#pragma once

#include "deliver/Handler.h"

#include <memory>
#include <vector>

// Owns every delivery handler and routes item rows to them.
namespace deliver::Registry
{
	// Builds the handler list (see Handlers.cpp). Call once from F4SEPlugin_Load.
	void Build();

	// kGameDataReady: hand each generated item row to the handler for its kind.
	void OnDataReady();

	// The row for an AP item ID, or nullptr if this build has no usable row for it.
	const generated::ItemRow* Find(std::int64_t a_apId);

	// Why the row's handler wants to wait right now, or empty. Game task only.
	std::string WaitReason(const generated::ItemRow& a_row);

	// Give a row returned by Find(). Game task only.
	void Deliver(const generated::ItemRow& a_row);

	// Handler::Update on every handler. Game task only.
	void Update();

	// Handler::OnPreLoad on every handler.
	void OnPreLoad();
}

namespace deliver
{
	// Defined in Handlers.cpp: the one list of handlers. Add new kinds there.
	std::vector<std::unique_ptr<Handler>> CreateHandlers();
}
