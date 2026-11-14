#include "papyrus/Natives.h"

#include "detect/MarkerDiscoveredDetector.h"

namespace papyrus::Natives
{
	namespace
	{
		constexpr auto kScript = "FO4AP"sv;

		// FO4AP.Log(string asMessage): write a line from a script into our log.
		// std::monostate fills the "self" slot: a global function has no object it is called on.
		void Log(std::monostate, RE::BSFixedString a_message)
		{
			REX::INFO("Papyrus: {}", a_message.c_str());
		}

		// Papyrus ints are signed 32-bit; form IDs pass through unchanged as bits.
		// Only plain values cross this bridge: returning TESObjectREFR* (an ObjectReference array)
		// crashed the script VM, see MarkerDiscoveredDetector.h.

		// FO4AP.GetMarkersToWatch(): form IDs of the listed map markers whose check has not fired yet.
		// A std::vector comes back to Papyrus as an array.
		std::vector<std::int32_t> GetMarkersToWatch(std::monostate)
		{
			std::vector<std::int32_t> out;
			for (const auto id : detect::MarkerDiscoveredDetector::PendingMarkerIDs()) {
				out.push_back(static_cast<std::int32_t>(id));
			}
			return out;
		}

		// FO4AP.MarkerDiscovered(int aiFormID): the shim saw this marker become discovered.
		void MarkerDiscovered(std::monostate, std::int32_t a_formID)
		{
			detect::MarkerDiscoveredDetector::ReportDiscovered(static_cast<std::uint32_t>(a_formID));
		}

		bool Bind(RE::BSScript::IVirtualMachine* a_vm)
		{
			if (!a_vm) {
				return false;
			}
			a_vm->BindNativeMethod(kScript, "Log"sv, Log, true);
			a_vm->BindNativeMethod(kScript, "GetMarkersToWatch"sv, GetMarkersToWatch, true);
			a_vm->BindNativeMethod(kScript, "MarkerDiscovered"sv, MarkerDiscovered, true);
			REX::INFO("Papyrus: natives bound on script {}", kScript);
			return true;
		}
	}

	bool Register()
	{
		const auto* papyrus = F4SE::GetPapyrusInterface();
		if (!papyrus || !papyrus->Register(Bind)) {
			REX::CRITICAL("Papyrus: could not register native functions");
			return false;
		}
		return true;
	}
}
