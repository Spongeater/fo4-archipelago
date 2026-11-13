#include "papyrus/Natives.h"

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

		bool Bind(RE::BSScript::IVirtualMachine* a_vm)
		{
			if (!a_vm) {
				return false;
			}
			a_vm->BindNativeMethod(kScript, "Log"sv, Log, true);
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
