ScriptName FO4AP_ShimQuestScript extends Quest
{Thin Papyrus shim for FO4Archipelago. Only reports what scripts can see to the DLL; holds no Archipelago logic.
Attached to the start-game-enabled quest FO4AP_ShimQuest in FO4Archipelago.esp.}

Event OnQuestInit()
	FO4AP.Log("Shim quest started")
EndEvent

; Spike B. Console: cqf FO4AP_ShimQuest TestMarkers
; Logs every map marker in the loaded area: is it visible on the map, can the player fast travel to it.
Function TestMarkers()
	Actor player = Game.GetPlayer()
	Form mapMarker = Game.GetFormFromFile(0x00000010, "Fallout4.esm") ; the MapMarker static every marker uses
	ObjectReference[] markers = player.FindAllReferencesOfType(mapMarker, 30000.0)
	FO4AP.Log("TestMarkers: " + markers.Length + " map markers within 30000 units")
	int i = 0
	While i < markers.Length
		ObjectReference m = markers[i]
		FO4AP.Log("TestMarkers: " + m + " visible=" + m.IsMapMarkerVisible() + " fastTravel=" + m.CanFastTravelToMarker() + " distance=" + (player.GetDistance(m) as int))
		i += 1
	EndWhile
EndFunction

; Spike C. Console: cqf FO4AP_ShimQuest TestStats
; Logs Pip-Boy stats read with Game.QueryStat. Names the game does not know should read 0.
Function TestStats()
	LogStat("People Killed")
	LogStat("Animals Killed")
	LogStat("Creatures Killed")
	LogStat("Robots Killed")
	LogStat("Synths Killed")
	LogStat("Turrets Killed")
	LogStat("Legendary Enemies Killed")
	LogStat("Locations Discovered")
	LogStat("Dungeons Cleared")
	LogStat("Quests Completed")
	LogStat("Main Quests Completed")
	LogStat("Side Quests Completed")
	LogStat("Misc Objectives Completed")
	LogStat("Bobbleheads Collected")
	LogStat("Magazines Found")
	LogStat("Days Passed")
EndFunction

Function LogStat(string asName)
	FO4AP.Log("TestStats: " + asName + " = " + Game.QueryStat(asName))
EndFunction
