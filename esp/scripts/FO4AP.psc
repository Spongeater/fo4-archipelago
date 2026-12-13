ScriptName FO4AP Native Hidden
{Native functions provided by FO4Archipelago.dll (plugin/src/papyrus). Scripts report here; the DLL decides.}

; Write a line into Documents/My Games/Fallout4/F4SE/FO4Archipelago.log.
Function Log(string asMessage) native global

; Form IDs of the map markers the DLL wants watched (their location check has not fired yet).
; Empty while no game is loaded. IDs, not ObjectReferences: returning objects from a native crashed the VM.
int[] Function GetMarkersToWatch() native global

; Tell the DLL that the marker with this form ID is now discovered (CanFastTravelToMarker turned true).
Function MarkerDiscovered(int aiFormID) native global

; Pip-Boy stat labels the DLL needs (stat_threshold checks that have not fired). Empty while no game is loaded.
string[] Function GetStatsToWatch() native global

; Hand the DLL the current value of one Pip-Boy stat (from Game.QueryStat).
Function ReportStat(string asName, int aiValue) native global

; Form IDs of the workshops the DLL wants watched (their unlock check has not fired yet). Empty while no game is loaded.
int[] Function GetWorkshopsToWatch() native global

; Tell the DLL that the workshop with this form ID now belongs to the player (WorkshopScript.OwnedByPlayer).
Function WorkshopOwned(int aiFormID) native global

; Flat pairs the DLL wants checked: quest form ID, stage, quest form ID, stage, ... Empty while no game is loaded.
int[] Function GetQuestStagesToWatch() native global

; Tell the DLL that Quest.IsStageDone is true for this quest and stage.
Function QuestStageDone(int aiQuestFormID, int aiStage) native global

; Form IDs of the quests whose completions the DLL counts (radiant quests). Empty while no game is loaded.
int[] Function GetCountedQuests() native global

; Tell the DLL that a stage was set on one of those quests (from a remote OnStageSet event).
Function CountedQuestStageSet(int aiQuestFormID, int aiStage) native global

; Trap spawns the DLL has delivered: flat pairs form ID (LVLN or NPC_), count, ... Taking them empties the queue.
int[] Function TakePendingSpawns() native global

; Base NPC form IDs of every companion record the DLL watches.
int[] Function GetCompanionsToWatch() native global

; Base NPC form IDs of the current companion and of the current Dogmeat slot (0 when empty).
Function ReportCompanions(int aiCompanionBase, int aiDogmeatBase) native global

; This companion record is in FollowersScript's HasBeenCompanionFaction (has been the player's companion).
Function ReportHasBeenCompanion(int aiBase) native global

; Companion actions the DLL decided on: flat list action (1 recruit the first alive record of the list,
; 2 dismiss), count, base form IDs..., action, ... Taking them empties the queue.
int[] Function TakeCompanionActions() native global

; Unique weapons the DLL has delivered, to build now: flat list form (leveled list or weapon), mod list count,
; FormList IDs..., mod count, ObjectMod IDs..., then the next weapon. Taking them empties the queue.
int[] Function TakePendingUniques() native global

; MCM panel. Several lines on the connection: state, server, slot, checks found, items received, last error.
string Function GetStatusText() native global

; Drop the connection, re-read FO4Archipelago.ini and connect again. Returns at once; the DLL reports the result.
Function Reconnect() native global

; [Debug] bDebugMode of FO4Archipelago.ini. SetDebugMode also writes it to the INI.
bool Function GetDebugMode() native global
Function SetDebugMode(bool abOn) native global

; [Archipelago] of FO4Archipelago.ini for the MCM text fields: asField is "server", "slot" or "password".
; A saved password reads back as "(saved)"; setting "(saved)" leaves it unchanged. Used on the next Reconnect.
string Function GetConnectionSetting(string asField) native global
bool Function SetConnectionSetting(string asField, string asValue) native global

; MCM Summon button: recruit an unlocked companion (asItemKey: their item's key, e.g. "companion.piper") and
; bring them to the player through TakeCompanionActions. Returns "" when queued, else the reason to show.
string Function SummonCompanion(string asItemKey) native global

; A notice the DLL wants shown in a message box now (for example: your faction turned on you), or "" for none.
string Function TakeNotice() native global
