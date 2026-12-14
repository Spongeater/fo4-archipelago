ScriptName FO4AP_ShimQuestScript extends Quest
{Thin Papyrus shim for FO4Archipelago. Reports what scripts can see to the DLL and carries out what only
Papyrus can do (trap spawns); holds no Archipelago logic.
Attached to the start-game-enabled quest FO4AP_ShimQuest in FO4Archipelago.esp.}

int Property MarkerTimerID = 1 AutoReadOnly
float Property MarkerPollSeconds = 5.0 AutoReadOnly

; Read by the MCM debug switch (PropertyValueBool); kept in step with the DLL on every poll.
bool Property MCM_DebugMode = false Auto
; Read by the MCM connection text fields (PropertyValueString); kept in step with the INI the same way.
; MCM_Password shows "(saved)" once one is saved, never the password itself.
string Property MCM_Server = "" Auto
string Property MCM_Slot = "" Auto
string Property MCM_Password = "" Auto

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
		SpawnPending()
		PollCompanions()
		CompanionActions()
		SpawnUniques()
		MCM_DebugMode = FO4AP.GetDebugMode()
		RefreshConnectionFields()
		ShowNotice()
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

; Traps: place the spawns the DLL delivered. The DLL already decided when (not in dialogue, not in Vault 111);
; this only does what needs Papyrus. Each actor appears disabled, moves 15-20 m behind the player
; (about 70 units per metre), snaps onto the navmesh so it can walk, then appears and attacks.
Function SpawnPending()
	int[] spawns = FO4AP.TakePendingSpawns()
	If spawns.Length == 0
		Return
	EndIf
	Actor player = Game.GetPlayer()
	int i = 0
	While i + 1 < spawns.Length
		Form f = Game.GetForm(spawns[i])
		int n = 0
		While f && n < spawns[i + 1]
			ObjectReference ref = player.PlaceAtMe(f, 1, false, true) ; initially disabled: nothing pops in at the player
			float angle = player.GetAngleZ() + 180.0 + Utility.RandomFloat(-40.0, 40.0) ; behind the player
			float dist = Utility.RandomFloat(1050.0, 1400.0)
			ref.MoveTo(player, dist * Math.Sin(angle), dist * Math.Cos(angle), 0.0) ; angle 0 = north (+Y), clockwise
			ref.MoveToNearestNavmeshLocation()
			ref.Enable()
			Actor a = ref as Actor
			If a
				a.StartCombat(player)
			EndIf
			FO4AP.Log("Trap: placed " + ref + " " + (ref.GetDistance(player) / 70.0) as int + " m from the player, enabled " + ref.IsEnabled())
			n += 1
		EndWhile
		FO4AP.Log("Trap: spawned " + n + " x " + f)
		i += 2
	EndWhile
EndFunction

; Companions: report who follows the player and which companions have followed before. The DLL decides.
Function PollCompanions()
	FollowersScript followers = FollowersScript.GetScript()
	If !followers
		Return
	EndIf
	; Former companions first: the DLL treats ReportCompanions as "the report is complete".
	int[] bases = FO4AP.GetCompanionsToWatch()
	int i = 0
	While i < bases.Length
		Actor a = UniqueActor(bases[i])
		If a && a.IsInFaction(followers.HasBeenCompanionFaction)
			FO4AP.ReportHasBeenCompanion(bases[i])
		EndIf
		i += 1
	EndWhile
	FO4AP.ReportCompanions(BaseID(followers.Companion.GetActorReference()), BaseID(followers.DogmeatCompanion.GetActorReference()))
EndFunction

; Carry out the companion actions the DLL queued: recruit (the first living record of the list, brought to
; the player) or dismiss.
Function CompanionActions()
	int[] actions = FO4AP.TakeCompanionActions()
	If actions.Length == 0
		Return
	EndIf
	FollowersScript followers = FollowersScript.GetScript()
	Actor player = Game.GetPlayer()
	int i = 0
	While i + 1 < actions.Length
		int kind = actions[i] ; not "action": Action is a Papyrus type
		int count = actions[i + 1]
		Actor a = None
		int n = 0
		While n < count && !a
			Actor candidate = UniqueActor(actions[i + 2 + n])
			If candidate && !candidate.IsDead() && !candidate.IsDisabled()
				a = candidate
			EndIf
			n += 1
		EndWhile
		If !a
			FO4AP.Log("Companion: no living actor for action " + kind)
			If kind == 1
				Debug.Notification("That companion can't come: they are dead or not in the world yet.")
			EndIf
		ElseIf kind == 1
			If IsDogmeat(a)
				followers.SetDogmeatCompanion(a)
			Else
				followers.SetCompanion(a)
			EndIf
			a.MoveTo(player)
			Debug.Notification(a.GetDisplayName() + " is on their way.")
			FO4AP.Log("Companion: recruited " + a)
		ElseIf kind == 2
			If IsDogmeat(a)
				followers.DismissDogmeatCompanion()
			Else
				followers.DismissCompanion(a)
			EndIf
			Debug.Notification(a.GetDisplayName() + " can't stay until their Archipelago item arrives.")
			FO4AP.Log("Companion: dismissed " + a)
		EndIf
		i += 2 + count
	EndWhile
EndFunction

; Unique weapons: build each the way CustomItemQuestScript.SpawnCustomItem does (place it disabled, attach its
; mod lists and mods, enable it), then move it into the player's inventory.
Function SpawnUniques()
	int[] u = FO4AP.TakePendingUniques()
	If u.Length == 0
		Return
	EndIf
	Actor player = Game.GetPlayer()
	int i = 0
	While i < u.Length
		Form f = Game.GetForm(u[i])
		ObjectReference item = None
		If f
			item = player.PlaceAtMe(f, 1, false, true) ; initially disabled
		EndIf
		int lists = u[i + 1]
		int n = 0
		While n < lists
			FormList mods = Game.GetForm(u[i + 2 + n]) as FormList
			int m = 0
			While item && mods && m < mods.GetSize()
				item.AttachMod(mods.GetAt(m) as ObjectMod)
				m += 1
			EndWhile
			n += 1
		EndWhile
		int k = i + 2 + lists
		int singles = u[k]
		n = 0
		While n < singles
			If item
				item.AttachMod(Game.GetForm(u[k + 1 + n]) as ObjectMod)
			EndIf
			n += 1
		EndWhile
		If item
			item.Enable()
			string name = item.GetDisplayName()
			Form base = item.GetBaseObject() ; read before AddItem: the reference goes into the inventory
			int before = player.GetItemCount(base)
			player.AddItem(item, 1, true) ; silent: the DLL shows its own "Received" message
			int after = player.GetItemCount(base)
			If after > before
				FO4AP.Log("Unique: built " + name + " (" + after + " of its base weapon held)")
			Else
				; 8h: Good Intentions was reported missing although it was built; log so the next case shows why.
				FO4AP.Log("Unique: built " + name + " but it is not in the inventory (held " + before + " -> " + after + ", base " + base + ")")
			EndIf
		Else
			FO4AP.Log("Unique: could not place form " + u[i])
		EndIf
		i = k + 1 + singles
	EndWhile
EndFunction

int Function BaseID(Actor a)
	If !a
		Return 0
	EndIf
	Return a.GetActorBase().GetFormID()
EndFunction

Actor Function UniqueActor(int aiBase)
	ActorBase base = Game.GetForm(aiBase) as ActorBase
	If !base
		Return None
	EndIf
	Return base.GetUniqueActor()
EndFunction

bool Function IsDogmeat(Actor a)
	Return a.GetRace() == Game.GetCommonProperties().DogmeatRace
EndFunction

; Spike B. Console: cqf FO4AP_ShimQuest TestMarkers
; Logs every map marker in the loaded area: is it visible on the map, can the player fast travel to it.
; Notices the DLL decided on (a faction kick-out): one message box, shown once.
Function ShowNotice()
	string notice = FO4AP.TakeNotice()
	If notice != ""
		Debug.MessageBox(notice)
	EndIf
EndFunction

;------------------------------------------------------------------------------------------------------------------
; MCM panel (MCM/Config/FO4Archipelago/config.json). Buttons call these on the shim quest.
;------------------------------------------------------------------------------------------------------------------

Function MCM_ShowStatus()
	Debug.MessageBox(FO4AP.GetStatusText())
EndFunction

Function MCM_Reconnect()
	FO4AP.Reconnect()
	Debug.Notification("Archipelago: connecting...")
EndFunction

; A connection text field was confirmed (Enter). asField: "server", "slot" or "password".
Function MCM_SetConnection(string asField, string asValue)
	If FO4AP.SetConnectionSetting(asField, asValue)
		Debug.Notification("Archipelago: saved. Press Connect to use it.")
	Else
		Debug.Notification("Archipelago: could not save to FO4Archipelago.ini; see the log.")
	EndIf
	RefreshConnectionFields() ; also replaces a typed password with "(saved)"
EndFunction

Function RefreshConnectionFields()
	MCM_Server = FO4AP.GetConnectionSetting("server")
	MCM_Slot = FO4AP.GetConnectionSetting("slot")
	MCM_Password = FO4AP.GetConnectionSetting("password")
EndFunction

; A Summon button: asItemKey is the companion item's key. The DLL decides whether they are unlocked.
Function MCM_Summon(string asItemKey)
	string reason = FO4AP.SummonCompanion(asItemKey)
	If reason != ""
		Debug.Notification(reason)
		Return
	EndIf
	CompanionActions() ; now, not at the next poll
EndFunction

; The switch passes its new value.
Function MCM_SetDebugMode(bool abOn)
	FO4AP.SetDebugMode(abOn)
	MCM_DebugMode = abOn
EndFunction

; Bring the current companion and Dogmeat to the player, however they were recruited.
Function MCM_TeleportCompanions()
	FollowersScript followers = FollowersScript.GetScript()
	Actor player = Game.GetPlayer()
	int moved = 0
	moved += TeleportToPlayer(followers.Companion.GetActorReference(), player)
	moved += TeleportToPlayer(followers.DogmeatCompanion.GetActorReference(), player)
	If moved == 0
		Debug.Notification("No companion is following you.")
	EndIf
EndFunction

int Function TeleportToPlayer(Actor akFollower, Actor akPlayer)
	If !akFollower || akFollower.IsDead()
		Return 0
	EndIf
	akFollower.MoveTo(akPlayer)
	Return 1
EndFunction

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
