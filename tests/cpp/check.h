#pragma once

// A tiny test helper shared by the files in tests/cpp. Each file has a Run...Tests() function; main.cpp
// calls them all. Exit code 0 = all passed.

#include <cstdio>

namespace tests
{
	inline int g_failed = 0;  // inline: one shared variable across files
}

// CHECK(x): print the line and keep going when x is false (like an assert that does not stop the run).
#define CHECK(x)                                                     \
	do {                                                             \
		if (!(x)) {                                                  \
			std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #x); \
			++tests::g_failed;                                       \
		}                                                            \
	} while (false)
