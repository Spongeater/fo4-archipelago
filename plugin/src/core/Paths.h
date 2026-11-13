#pragma once

#include <REX/W32/OLE32.h>
#include <REX/W32/SHELL32.h>

// Well-known folders.
namespace core::Paths
{
	// Documents/My Games/Fallout4/F4SE (where the log lives). Empty on failure.
	inline std::filesystem::path F4SEUserDir()
	{
		wchar_t*   buffer = nullptr;
		const auto result = REX::W32::SHGetKnownFolderPath(REX::W32::FOLDERID_Documents, REX::W32::KF_FLAG_DEFAULT, nullptr, &buffer);
		// unique_ptr with a custom deleter frees the buffer when it goes out of scope.
		std::unique_ptr<wchar_t[], decltype(&REX::W32::CoTaskMemFree)> owned(buffer, REX::W32::CoTaskMemFree);
		if (result != 0 || !owned) {
			return {};
		}
		return std::filesystem::path(owned.get()) / "My Games" / F4SE::GetSaveFolderName() / "F4SE";
	}
}
