-- Fallout 4 Archipelago: F4SE plugin build.
-- Build:   xmake            (release with debug info by default, see README)
-- Install: xmake install    (copies DLL, ESP and INI into $XSE_FO4_MODS_PATH/FO4Archipelago)

set_xmakever("3.0.0")
set_project("FO4Archipelago")
set_version("0.0.1")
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

target("FO4Archipelago", function()
    add_rules("commonlibf4.plugin", {
        name        = "FO4Archipelago",
        author      = "Spongeater",
        description = "Archipelago multiworld client for Fallout 4"
    })

    -- CommonLibF4 would otherwise copy files after every build, straight into the game's
    -- Data folder when XSE_FO4_MODS_PATH is unset. Only copy on an explicit `xmake install`.
    set_values("commonlib.plugin.install", false)

    add_packages("simpleini")
    add_defines("NOMINMAX")

    -- Regenerate the C++ check table from data/ (writes only when the data changed).
    before_build(function (target)
        os.vrunv("python", { path.join(os.projectdir(), "tools", "gen_tables.py") })
    end)

    add_files("plugin/src/**.cpp")
    add_includedirs("plugin/include", "plugin/src")
    add_headerfiles("plugin/include/**.h", "plugin/src/**.h")
    set_pcxxheader("plugin/include/PCH.h")

    -- Extra files that ship beside the DLL. The ESP goes to the mod root (Data/),
    -- the INI next to the DLL (Data/F4SE/Plugins/).
    add_installfiles("esp/(*.esp)")
    add_installfiles("plugin/dist/(*.ini)", { prefixdir = "F4SE/Plugins" })
end)
