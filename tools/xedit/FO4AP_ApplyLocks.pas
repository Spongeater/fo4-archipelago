{
  FO4AP_ApplyLocks: lock doors in FO4Archipelago.esp from FO4AP_locks.tsv (generated from data/esp/locks.json
  by tools/gen_tables.py). Phase 6h: the two outside doors into Fort Hagen get a Master lock that
  Kellogg's House Key opens, so Reunions waits for the key (or Locksmith rank 3).

  Each line: door plugin, door local ID, lock level (Novice/Advanced/Expert/Master), key plugin, key local ID,
  label. The winning copy of the door reference is copied into FO4Archipelago.esp as an override and its
  Lock Data (XLOC) is set. Running it twice changes nothing more.

  Use: copy FO4AP_ApplyLocks.pas and FO4AP_locks.tsv into FO4Edit's "Edit Scripts" folder. Load all plugins
  including FO4Archipelago.esp, right-click anywhere > Apply Script > FO4AP_ApplyLocks, save
  FO4Archipelago.esp (close FO4Edit and tick it), then copy it to the repo's esp/ folder.
}
unit FO4AP_ApplyLocks;

const
  TargetPlugin = 'FO4Archipelago.esp';
  LockFile = 'FO4AP_locks.tsv';

var
  esp: IInterface;
  done, failed: integer;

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

// A record of a plugin by its local form ID (the plugin's own records carry its master count as the top byte).
function RecordOf(pluginName: string; localID: integer): IInterface;
var
  f: IInterface;
begin
  Result := nil;
  f := FindFile(pluginName);
  if not Assigned(f) then begin
    AddMessage('FO4AP: plugin not loaded: ' + pluginName);
    Exit;
  end;
  Result := RecordByFormID(f, (MasterCount(f) shl 24) or localID, True);
  if not Assigned(Result) then
    AddMessage('FO4AP: no record ' + IntToHex(localID, 6) + ' in ' + pluginName);
end;

// The override of a record in FO4Archipelago.esp, copied from the winning copy if not there yet.
function OverrideInEsp(rec: IInterface): IInterface;
var
  win: IInterface;
  i: integer;
begin
  for i := 0 to Pred(OverrideCount(rec)) do
    if SameText(GetFileName(GetFile(OverrideByIndex(rec, i))), TargetPlugin) then begin
      Result := OverrideByIndex(rec, i);
      Exit;
    end;
  win := WinningOverride(rec);
  AddMasterIfMissing(esp, GetFileName(GetFile(MasterOrSelf(rec))));
  AddMasterIfMissing(esp, GetFileName(GetFile(win)));
  Result := wbCopyElementToFile(win, esp, False, True);
  AddMessage('FO4AP: ' + Name(Result) + ' copied from ' + GetFileName(GetFile(win)));
end;

procedure ApplyLock(doorPlugin: string; doorID: integer; level, keyPlugin: string; keyID: integer; lbl: string);
var
  door, key, ref, xloc: IInterface;
begin
  door := RecordOf(doorPlugin, doorID);
  key := RecordOf(keyPlugin, keyID);
  if not Assigned(door) or not Assigned(key) then begin
    Inc(failed);
    Exit;
  end;
  ref := OverrideInEsp(door);
  AddMasterIfMissing(esp, GetFileName(GetFile(MasterOrSelf(key))));
  xloc := ElementBySignature(ref, 'XLOC');
  if not Assigned(xloc) then
    xloc := Add(ref, 'XLOC', True);
  SetElementEditValues(xloc, 'Level', level);
  SetElementNativeValues(xloc, 'Key', GetLoadOrderFormID(key));
  // Logged so the result can be checked: the level's stored number and the key.
  AddMessage('FO4AP: ' + lbl + ' ' + Name(ref) + ': Level=' + GetElementEditValues(xloc, 'Level') +
    ' (' + IntToStr(GetElementNativeValues(xloc, 'Level')) + '), Key=' + GetElementEditValues(xloc, 'Key') +
    ', Flags=' + GetElementEditValues(xloc, 'Flags'));
  if GetElementEditValues(xloc, 'Level') <> level then begin
    AddMessage('FO4AP: ' + lbl + ': level did not take the value ' + level);
    Inc(failed);
    Exit;
  end;
  Inc(done);
end;

function Initialize: integer;
var
  lines, fields: TStringList;
  i: integer;
begin
  Result := 0;
  esp := FindFile(TargetPlugin);
  if not Assigned(esp) then begin
    AddMessage('FO4AP: load ' + TargetPlugin + ' first');
    Result := 1;
    Exit;
  end;
  lines := TStringList.Create;
  fields := TStringList.Create;
  try
    fields.Delimiter := #9;
    fields.StrictDelimiter := True;
    lines.LoadFromFile(ScriptsPath + LockFile);
    for i := 0 to Pred(lines.Count) do begin
      if (lines[i] = '') or (Copy(lines[i], 1, 1) = '#') then Continue;
      fields.DelimitedText := lines[i];
      ApplyLock(fields[0], StrToInt('$' + fields[1]), fields[2], fields[3], StrToInt('$' + fields[4]), fields[5]);
    end;
  finally
    lines.Free;
    fields.Free;
  end;
  // IntToStr, not Format: xEdit's script engine rejects these globals as %d arguments.
  AddMessage('FO4AP: ' + IntToStr(done) + ' door(s) locked, ' + IntToStr(failed) + ' failed. Save ' + TargetPlugin +
    ' and copy it to the repo''s esp/ folder.');
end;

end.
