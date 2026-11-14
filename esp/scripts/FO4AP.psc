ScriptName FO4AP Native Hidden
{Native functions provided by FO4Archipelago.dll (plugin/src/papyrus). Scripts report here; the DLL decides.}

; Write a line into Documents/My Games/Fallout4/F4SE/FO4Archipelago.log.
Function Log(string asMessage) native global

; Form IDs of the map markers the DLL wants watched (their location check has not fired yet).
; Empty while no game is loaded. IDs, not ObjectReferences: returning objects from a native crashed the VM.
int[] Function GetMarkersToWatch() native global

; Tell the DLL that the marker with this form ID is now discovered (CanFastTravelToMarker turned true).
Function MarkerDiscovered(int aiFormID) native global
