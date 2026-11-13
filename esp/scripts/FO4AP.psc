ScriptName FO4AP Native Hidden
{Native functions provided by FO4Archipelago.dll (plugin/src/papyrus). Scripts report here; the DLL decides.}

; Write a line into Documents/My Games/Fallout4/F4SE/FO4Archipelago.log.
Function Log(string asMessage) native global

; Map markers the DLL wants watched (their location check has not fired yet). Empty while no game is loaded.
ObjectReference[] Function GetMarkersToWatch() native global

; Tell the DLL that this marker is now discovered (CanFastTravelToMarker turned true).
Function MarkerDiscovered(ObjectReference akMarker) native global
