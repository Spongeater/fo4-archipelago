// Tests for the parts of the DLL that need no game. Build and run with
//     xmake build FO4APTests && xmake run FO4APTests
// Exit code 0 = all passed.

#include "check.h"

void RunCausesTests();
void RunSaveFormatTests();

int main()
{
	RunCausesTests();
	RunSaveFormatTests();
	std::printf(tests::g_failed ? "%d check(s) failed\n" : "all checks passed\n", tests::g_failed);
	return tests::g_failed ? 1 : 0;
}
