{
  FO4AP_CreateTokens: the aid items the player spends (phase 7b). Creates them in FO4Archipelago.esp at fixed
  form IDs (the data names them, data/items/tokens.json):

    Legendary Spawner Token  FO4AP_LegendarySpawnerToken  00C010  (copy of Purified Water 0366C0)

  Each token is a copy of a vanilla aid item (same model) with no weight, no value, no keywords (so no drinking
  animation and no thirst in Survival), no food or medicine flag, and one effect of magnitude 0 left so the game
  still lets you use it. Using one is what the DLL listens for (equip event). Running it twice changes nothing
  more.

  Use: copy this file into FO4Edit's "Edit Scripts" folder. Load all plugins including FO4Archipelago.esp,
  right-click anywhere > Apply Script > FO4AP_CreateTokens, save FO4Archipelago.esp (close FO4Edit and tick it),
  run Clean Masters if new masters appeared, then copy it to the repo's esp/ folder.
}
unit FO4AP_CreateTokens;

const
  TargetPlugin = 'FO4Archipelago.esp';

var
  esp, master: IInterface;
  created, problems: integer;

function FindFile(name: string): IInterface;
var
  i: integer;
begin
  Result := nil;
  for i := 0 to Pred(FileCount) do
    if SameText(GetFileName(FileByIndex(i)), name) then begin
      Result := FileByIndex(i);
      Exit;
    end;
end;

// A plugin's own record by its local form ID (its own records carry its master count as the top byte).
function OwnRecord(f: IInterface; localID: integer): IInterface;
begin
  Result := RecordByFormID(f, (MasterCount(f) shl 24) or localID, True);
end;

procedure EnsureToken(newID, baseID: integer; edid, fullName: string);
var
  base, rec, effects: IInterface;
begin
  rec := OwnRecord(esp, newID);
  if Assigned(rec) then begin
    if (Signature(rec) <> 'ALCH') or (EditorID(rec) <> edid) then begin
      AddMessage('FO4AP: ' + TargetPlugin + ':' + IntToHex(newID, 6) + ' is ' + Name(rec) + ', expected ALCH ' + edid);
      Inc(problems);
    end else
      AddMessage('FO4AP: ' + Name(rec) + ' already there');
    Exit;
  end;
  base := OwnRecord(master, baseID);
  if not Assigned(base) or (Signature(base) <> 'ALCH') then begin
    AddMessage('FO4AP: no Fallout4.esm aid item ' + IntToHex(baseID, 6));
    Inc(problems);
    Exit;
  end;
  base := WinningOverride(base);
  AddMasterIfMissing(esp, 'Fallout4.esm');
  rec := wbCopyElementToFile(base, esp, True, True);  // True: a new record, not an override
  SetEditorID(rec, edid);
  // Move it to the reserved ID: the data and the DLL name it by plugin + local ID.
  SetLoadOrderFormID(rec, (GetLoadOrderFileID(esp) shl 24) or newID);
  SetElementEditValues(rec, 'FULL', fullName);
  SetElementNativeValues(rec, 'DATA', 0.0);         // weight
  SetElementNativeValues(rec, 'ENIT\Value', 0);
  SetElementNativeValues(rec, 'ENIT\Flags', 0);      // not food, not medicine
  RemoveElement(rec, 'KWDA');
  RemoveElement(rec, 'KSIZ');
  effects := ElementByName(rec, 'Effects');
  while ElementCount(effects) > 1 do
    RemoveElement(effects, ElementByIndex(effects, 1));
  if ElementCount(effects) = 1 then begin
    SetElementNativeValues(ElementByIndex(effects, 0), 'EFIT\Magnitude', 0.0);
    SetElementNativeValues(ElementByIndex(effects, 0), 'EFIT\Duration', 0);
  end;
  AddMessage('FO4AP: created ' + Name(rec) + ' (weight ' + GetElementEditValues(rec, 'DATA') + ', ' +
    IntToStr(ElementCount(effects)) + ' effect(s))');
  Inc(created);
end;

function Initialize: integer;
begin
  Result := 0;
  esp := FindFile(TargetPlugin);
  master := FindFile('Fallout4.esm');
  if not Assigned(esp) or not Assigned(master) then begin
    AddMessage('FO4AP: load ' + TargetPlugin + ' and Fallout4.esm first');
    Result := 1;
    Exit;
  end;
  EnsureToken($00C010, $0366C0, 'FO4AP_LegendarySpawnerToken', 'Legendary Spawner Token');
  // IntToStr, not Format: xEdit's script engine rejects these globals as %d arguments.
  AddMessage('FO4AP: ' + IntToStr(created) + ' token(s) created, ' + IntToStr(problems) + ' problem(s). Save ' +
    TargetPlugin + ' and copy it to the repo''s esp/ folder.');
end;

end.
