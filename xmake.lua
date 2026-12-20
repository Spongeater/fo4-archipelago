-- Fallout 4 Archipelago: F4SE plugin build.
-- Build:   xmake            (release with debug info by default, see docs/development.md)
-- Install: xmake install    (copies DLL, ESP and INI into $XSE_FO4_MODS_PATH/FO4Archipelago,
--                            and the apworld into Archipelago's custom_worlds folder)

set_xmakever("3.0.0")
set_project("FO4Archipelago")
set_version("1.2.0")
set_arch("x64")
set_defaultplat("windows")  -- otherwise xmake run from Git Bash picks MinGW
set_languages("c++23")
set_warnings("allextra")
set_encodings("utf-8")

add_rules("mode.debug", "mode.releasedbg")
set_defaultmode("releasedbg")
add_rules("plugin.vsxmake.autoupdate")

includes("extern/commonlibf4")

-- INI parser. Same version CommonLibF4 itself pins for its optional INI support.
add_requires("simpleini v4.25")

-- Archipelago client (apclientpp) dependencies. The header-only libraries whose versions must
-- match each other (asio, websocketpp, wswrap, apclientpp) are pinned submodules in extern/.
add_requires("nlohmann_json v3.12.0", "valijson v1.1.3")
add_requires("zlib v1.3.2")                                     -- websocket compression
add_requires("openssl3 3.6.5", { configs = { shared = false } }) -- wss://, linked into the DLL

target("FO4Archipelago", function()
    add_rules("commonlibf4.plugin", {
        name        = "FO4Archipelago",
        author      = "Spongeater",
        description = "Archipelago multiworld client for Fallout 4"
    })

    -- CommonLibF4 would otherwise copy files after every build, straight into the game's
    -- Data folder when XSE_FO4_MODS_PATH is unset. Only copy on an explicit `xmake install`.
    set_values("commonlib.plugin.install", false)

    add_packages("simpleini", "nlohmann_json", "valijson", "zlib", "openssl3")
    add_defines("NOMINMAX")

    -- sysincludedirs: third-party headers, so their warnings are not ours.
    add_sysincludedirs(
        "extern/apclientpp",
        "extern/wswrap/include",
        "extern/websocketpp",
        "extern/asio/asio/include")
    add_defines(
        "ASIO_STANDALONE",            -- asio without Boost
        "ASIO_NO_WIN32_LEAN_AND_MEAN", -- keep wincrypt in windows.h (wswrap loads Windows certs)
        "_WEBSOCKETPP_CPP11_STL_",    -- websocketpp uses the standard library, not Boost
        "_WIN32_WINNT=0x0A00")        -- Windows 10 API level for asio
    add_syslinks("crypt32", "ws2_32", "mswsock", "advapi32", "user32")

    -- Regenerate the C++ check table from data/ (writes only when the data changed), and compile
    -- changed Papyrus scripts (skipped with a note when the Creation Kit compiler is not installed).
    before_build(function (target)
        os.vrunv("python", { path.join(os.projectdir(), "tools", "gen_tables.py") })
        os.vrunv("python", { path.join(os.projectdir(), "tools", "papyrus.py") })
    end)

    add_files("plugin/src/**.cpp")
    add_includedirs("plugin/include", "plugin/src")
    add_headerfiles("plugin/include/**.h", "plugin/src/**.h")
    set_pcxxheader("plugin/include/PCH.h")

    -- Extra files that ship beside the DLL. The ESP goes to the mod root (Data/),
    -- the INI next to the DLL (Data/F4SE/Plugins/).
    add_installfiles("esp/(*.esp)")
    add_installfiles("plugin/dist/(*.ini)", { prefixdir = "F4SE/Plugins" })
    add_installfiles("data/deathlink/(FO4Archipelago_DeathLink.json)", { prefixdir = "F4SE/Plugins" })  -- editable DeathLink causes
    add_installfiles("plugin/dist/(FO4Archipelago/*.pem)", { prefixdir = "F4SE/Plugins" })
    -- Papyrus shim: compiled scripts to Data/Scripts/, sources to Data/Scripts/Source/User/ for the CK.
    add_installfiles("build/papyrus/(*.pex)", { prefixdir = "Scripts" })
    add_installfiles("esp/scripts/(*.psc)", { prefixdir = "Scripts/Source/User" })
    -- Mod Configuration Menu panel (needs the MCM mod; without it the file does nothing).
    add_installfiles("mcm/(config.json)", { prefixdir = "MCM/Config/FO4Archipelago" })

    -- Also rebuild the apworld and copy it into Archipelago (AP_CUSTOM_WORLDS, default
    -- C:/ProgramData/Archipelago/custom_worlds), so the options page never shows an old build.
    after_install(function (target)
        os.vrunv("python", { path.join(os.projectdir(), "tools", "apworld.py"), "install" })
    end)
end)

-- Tests for the parts of the DLL that need no game (DeathLink cause templates, co-save format).
-- Not built by default:  xmake build FO4APTests && xmake run FO4APTests
target("FO4APTests", function()
    set_kind("binary")
    set_default(false)
    add_packages("nlohmann_json")
    add_files("plugin/src/deathlink/Causes.cpp", "plugin/src/state/SaveFormat.cpp", "tests/cpp/*.cpp")
    add_includedirs("plugin/src")
end)
