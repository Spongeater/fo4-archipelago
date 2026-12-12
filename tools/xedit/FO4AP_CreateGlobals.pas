{
  FO4AP_CreateGlobals: global variables of FO4Archipelago.esp that the DLL sets when an unlock item arrives
  (set_global rows, data/items/unlocks.json). Created at fixed form IDs, value 0:

    FO4AP_BothCompanions  00C020  Best Friends: Dogmeat and a companion together (esp/scripts/FollowersScript.psc)

  Each is a copy of a vanilla global (PlayerHasActiveDogmeatCompanion 145868) with a new editor ID and value 0.
  Running it twice changes nothing more.

  Use: copy this file into FO4Edit's "Edit Scripts" folder. Load all plugins including FO4Archipelago.esp,
  right-click anywhere > Apply Script > FO4AP_CreateGlobals, save FO4Archipelago.esp (close FO4Edit and tick it),
  run Clean Masters if new masters appeared, then copy it to the repo's esp/ folder.
}
unit FO4AP_CreateGlobals;

const
  TargetPlugin = 'FO4Archipelago.esp';
  TemplateID = $145868;  // PlayerHasActiveDogmeatCompanion (GLOB, Fallout4.esm)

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

procedure EnsureGlobal(newID: integer; edid: string);
var
  template, rec: IInterface;
begin
  rec := OwnRecord(esp, newID);
  if Assigned(rec) then begin
    if (Signature(rec) <> 'GLOB') or (EditorID(rec) <> edid) then begin
      AddMessage('FO4AP: ' + TargetPlugin + ':' + IntToHex(newID, 6) + ' is ' + Name(rec) + ', expected GLOB ' + edid);
      Inc(problems);
    end else
      AddMessage('FO4AP: ' + Name(rec) + ' already there');
    Exit;
  end;
  template := OwnRecord(master, TemplateID);
  if not Assigned(template) or (Signature(template) <> 'GLOB') then begin
    AddMessage('FO4AP: no Fallout4.esm global ' + IntToHex(TemplateID, 6));
    Inc(problems);
    Exit;
  end;
  AddMasterIfMissing(esp, 'Fallout4.esm');
  rec := wbCopyElementToFile(template, esp, True, True);  // True: a new record, not an override
  SetEditorID(rec, edid);
  // Move it to the reserved ID: the data and the scripts name it by plugin + local ID.
  SetLoadOrderFormID(rec, (GetLoadOrderFileID(esp) shl 24) or newID);
  SetElementNativeValues(rec, 'FLTV', 0.0);
  AddMessage('FO4AP: created ' + Name(rec) + ' = ' + GetElementEditValues(rec, 'FLTV'));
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
  EnsureGlobal($00C020, 'FO4AP_BothCompanions');
  // IntToStr, not Format: xEdit's script engine rejects these globals as %d arguments.
  AddMessage('FO4AP: ' + IntToStr(created) + ' global(s) created, ' + IntToStr(problems) + ' problem(s). Save ' +
    TargetPlugin + ' and copy it to the repo''s esp/ folder.');
end;

end.
