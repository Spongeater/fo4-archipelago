ScriptName FO4AP_ShimQuestScript extends Quest
{Thin Papyrus shim for FO4Archipelago. Only reports what scripts can see to the DLL; holds no Archipelago logic.
Attached to the start-game-enabled quest FO4AP_ShimQuest in FO4Archipelago.esp.}

int Property MarkerTimerID = 1 AutoReadOnly
float Property MarkerPollSeconds = 5.0 AutoReadOnly

int CountedQuestsRegistered = 0 ; how many counted quests have a remote OnStageSet registration (saved with the game)

Event OnQuestInit()
	FO4AP.Log("Shim quest started")
	StartTimer(MarkerPollSeconds, MarkerTimerID) ; timers are saved with the game, so polling survives reloads
EndEvent

Event OnTimer(int aiTimerID)
	If aiTimerID == MarkerTimerID
		PollMarkers()
		PollStats()
		PollWorkshops()
		PollQuestStages()
		RegisterCountedQuests()
		StartTimer(MarkerPollSeconds, MarkerTimerID)
	EndIf
EndEvent

; Location discovery: report every watched marker the player can now fast travel to (phase 4 spike B).
; The DLL decides which markers matter and ignores repeats.
Function PollMarkers()
	int[] ids = FO4AP.GetMarkersToWatch()
	int i = 0
	While i < ids.Length
		ObjectReference marker = Game.GetForm(ids[i]) as ObjectReference
		If marker && marker.CanFastTravelToMarker()
			FO4AP.MarkerDiscovered(ids[i])
		EndIf
		i += 1
	EndWhile
EndFunction

; Workshops unlocked: report every watched workshop the player now owns. The DLL ignores repeats.
Function PollWorkshops()
	int[] ids = FO4AP.GetWorkshopsToWatch()
	int i = 0
	While i < ids.Length
		WorkshopScript workshop = Game.GetForm(ids[i]) as WorkshopScript ; "as" gives None if the script is not attached
		If workshop && workshop.OwnedByPlayer
			FO4AP.WorkshopOwned(ids[i])
		EndIf
		i += 1
	EndWhile
EndFunction

; Quest stages: report every watched (quest, stage) pair whose stage is done. The DLL ignores repeats.
Function PollQuestStages()
	int[] pairs = FO4AP.GetQuestStagesToWatch()
	int i = 0
	While i + 1 < pairs.Length
		Quest q = Game.GetForm(pairs[i]) as Quest
		If q && q.IsStageDone(pairs[i + 1])
			FO4AP.QuestStageDone(pairs[i], pairs[i + 1])
		EndIf
		i += 2
	EndWhile
EndFunction

; Radiant counters: listen for OnStageSet on every counted quest. Registrations are saved with the game, so
; this only runs again when the DLL's list changes length (a new mod version) or on a new game.
Function RegisterCountedQuests()
	int[] ids = FO4AP.GetCountedQuests()
	If ids.Length == 0 || ids.Length == CountedQuestsRegistered
		Return
	EndIf
	int i = 0
	While i < ids.Length
		Quest q = Game.GetForm(ids[i]) as Quest
		If q
			RegisterForRemoteEvent(q, "OnStageSet")
		EndIf
		i += 1
	EndWhile
	CountedQuestsRegistered = ids.Length
	FO4AP.Log("Registered OnStageSet on " + ids.Length + " counted quests")
EndFunction

; Remote event: a stage was set on a counted quest. The DLL decides whether it is a completion.
Event Quest.OnStageSet(Quest akSender, int auiStageID, int auiItemID)
	FO4AP.CountedQuestStageSet(akSender.GetFormID(), auiStageID)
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

; Stat checks: report every Pip-Boy stat the DLL asks for. The DLL sums them and decides (phase 4 spike C).
Function PollStats()
	string[] names = FO4AP.GetStatsToWatch()
	int i = 0
	While i < names.Length
		FO4AP.ReportStat(names[i], Game.QueryStat(names[i]))
		i += 1
	EndWhile
EndFunction

; Spike C. Console: cqf FO4AP_ShimQuest TestStats
; Logs every Pip-Boy stat read with Game.QueryStat. The names are the labels the game itself uses
; (found beside its sMiscStat* settings in Fallout4.exe). Compare non-zero lines with Pip-Boy > Data > Stats.
Function TestStats()
	LogStat("Animals Friended")
	LogStat("Animals Killed")
	LogStat("Armor Improved")
	LogStat("Assaults")
	LogStat("Backstabs")
	LogStat("Bobbleheads Collected")
	LogStat("Bright Ideas")
	LogStat("Buildings")
	LogStat("Caps Found")
	LogStat("Chems Crafted")
	LogStat("Chems Taken")
	LogStat("Chests Looted")
	LogStat("Computers Hacked")
	LogStat("Cores Ejected")
	LogStat("Corpses Eaten")
	LogStat("Creatures Killed")
	LogStat("Critical Strikes")
	LogStat("Days Passed")
	LogStat("Days Survived")
	LogStat("Dungeons Cleared")
	LogStat("Fatman Deaths")
	LogStat("Food")
	LogStat("Food Cooked")
	LogStat("Food Eaten")
	LogStat("Four Leaf Clovers")
	LogStat("Fusion Cores Consumed")
	LogStat("Grand Slams")
	LogStat("Grim Reaper Sprints")
	LogStat("Happiness")
	LogStat("Hours Slept")
	LogStat("Hours Waiting")
	LogStat("Intimidations")
	LogStat("Investments Made")
	LogStat("Items Scrapped")
	LogStat("Items Stolen")
	LogStat("Junk Collected")
	LogStat("Legendary Enemies Killed")
	LogStat("Locations Discovered")
	LogStat("Locks Picked")
	LogStat("Main Quests Completed")
	LogStat("Mines Disarmed")
	LogStat("Misc Objectives Completed")
	LogStat("Money Shots")
	LogStat("Most Caps Carried")
	LogStat("Murders")
	LogStat("Mysterious Stranger Visits")
	LogStat("Objects Built")
	LogStat("Pants Exploded")
	LogStat("Paralyzing Punches")
	LogStat("People")
	LogStat("People Killed")
	LogStat("Plants Harvested")
	LogStat("Pockets Picked")
	LogStat("Power")
	LogStat("Quests Completed")
	LogStat("Ricochets")
	LogStat("Robots Disabled")
	LogStat("Robots Killed")
	LogStat("Sandman Kills")
	LogStat("Side Quests Completed")
	LogStat("Skill Books Read")
	LogStat("Sneak Attacks")
	LogStat("Speech Successes")
	LogStat("Stimpaks Taken")
	LogStat("Synths Killed")
	LogStat("Times Addicted")
	LogStat("Trespasses")
	LogStat("Turrets Killed")
	LogStat("Wasteland Whispers")
	LogStat("Water")
	LogStat("Weapons Disarmed")
	LogStat("Weapons Improved")
	LogStat("Workshops Unlocked")
	LogStat("Brotherhood of Steel Quests Completed")
	LogStat("Institute Quests Completed")
	LogStat("Minutemen Quests Completed")
	LogStat("Railroad Quests Completed")
	LogStat("Automatron Quests Completed")
	LogStat("Fits of Rage")
	LogStat("RadAway Taken")
	LogStat("Rad-X Taken")
	LogStat("Supply Lines Created")
	LogStat("Atomic Command Holotape Game")
	LogStat("Grognak Holotape Game")
	LogStat("Pipfall Holotape Game")
	LogStat("Red Menace Holotape Game")
	LogStat("Zeta Invaders Holotape Game")
EndFunction

Function LogStat(string asName)
	FO4AP.Log("TestStats: " + asName + " = " + Game.QueryStat(asName))
EndFunction
