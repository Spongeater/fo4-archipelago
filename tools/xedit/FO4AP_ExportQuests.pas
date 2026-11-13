{
  FO4AP_ExportQuests: export every QUST record to two TSV files (reference only).

  quests.tsv  plugin, local form ID, editor ID, name, winning plugin, flags, type
  stages.tsv  plugin, local form ID, editor ID, stage index, stage flags, log entry index, log entry flags

  Only the record's original (master) copy defines plugin + local ID. Name, flags and
  stages come from the winning override, so UFO4P edits are visible.
  Output is reference data for tools/validate_quests.py. It never becomes locations directly.

  Use: FO4Edit, load all plugins, right-click anywhere > Apply Script > FO4AP_ExportQuests.
  The script runs once over every loaded file; the selection does not matter.
}
unit FO4AP_ExportQuests;

var
  slQuests, slStages: TStringList;

function Clean(s: string): string;
begin
  // Tabs and line breaks would break the TSV columns.
  s := StringReplace(s, #9, ' ', [rfReplaceAll]);
  s := StringReplace(s, #13, ' ', [rfReplaceAll]);
  Result := StringReplace(s, #10, ' ', [rfReplaceAll]);
end;

// "name=value; name=value" for every child of an element, so field names are not guessed.
function DumpChildren(e: IInterface): string;
var
  i: integer;
  c: IInterface;
begin
  Result := '';
  if not Assigned(e) then Exit;
  for i := 0 to Pred(ElementCount(e)) do begin
    c := ElementByIndex(e, i);
    if Result <> '' then Result := Result + '; ';
    Result := Result + Name(c) + '=' + GetEditValue(c);
  end;
end;

procedure ExportQuest(master: IInterface);
var
  win, stages, stage, indx, entries, entry: IInterface;
  plugin, localId, edid: string;
  i, j: integer;
begin
  win := WinningOverride(master);
  plugin := GetFileName(GetFile(master));
  // FixedFormID is file-relative; the low 24 bits are the local ID.
  localId := IntToHex(FixedFormID(master) and $00FFFFFF, 6);
  edid := EditorID(master);

  slQuests.Add(
    plugin + #9 + localId + #9 + edid + #9 +
    Clean(GetElementEditValues(win, 'FULL')) + #9 +
    GetFileName(GetFile(win)) + #9 +
    Clean(DumpChildren(ElementBySignature(win, 'DNAM'))));

  stages := ElementByName(win, 'Stages');
  for i := 0 to Pred(ElementCount(stages)) do begin
    stage := ElementByIndex(stages, i);
    indx := ElementBySignature(stage, 'INDX');
    entries := ElementByName(stage, 'Log Entries');
    if ElementCount(entries) = 0 then
      slStages.Add(plugin + #9 + localId + #9 + edid + #9 +
        GetEditValue(ElementByIndex(indx, 0)) + #9 +
        Clean(DumpChildren(indx)) + #9 + '' + #9 + '')
    else
      for j := 0 to Pred(ElementCount(entries)) do begin
        entry := ElementByIndex(entries, j);
        slStages.Add(plugin + #9 + localId + #9 + edid + #9 +
          GetEditValue(ElementByIndex(indx, 0)) + #9 +
          Clean(DumpChildren(indx)) + #9 + IntToStr(j) + #9 +
          Clean(GetEditValue(ElementBySignature(entry, 'QSDT'))));
      end;
  end;
end;

function Initialize: integer;
var
  i, j: integer;
  f, grp, rec: IInterface;
  outDir: string;
begin
  slQuests := TStringList.Create;
  slStages := TStringList.Create;
  slQuests.Add('plugin'#9'local_id'#9'edid'#9'name'#9'winning_plugin'#9'dnam');
  slStages.Add('plugin'#9'local_id'#9'edid'#9'stage'#9'indx'#9'log_entry'#9'log_flags');

  for i := 0 to Pred(FileCount) do begin
    f := FileByIndex(i);
    grp := GroupBySignature(f, 'QUST');
    for j := 0 to Pred(ElementCount(grp)) do begin
      rec := ElementByIndex(grp, j);
      // Only originals; overrides are reached through WinningOverride.
      if Signature(rec) = 'QUST' then
        if IsMaster(rec) then
          ExportQuest(rec);
    end;
  end;

  outDir := ProgramPath + 'FO4AP_Export\';
  if not InputQuery('FO4AP export', 'Output folder (copy files to data/dump/ afterwards):', outDir) then begin
    Result := 1;
    Exit;
  end;
  ForceDirectories(outDir);
  slQuests.SaveToFile(IncludeTrailingPathDelimiter(outDir) + 'quests.tsv');
  slStages.SaveToFile(IncludeTrailingPathDelimiter(outDir) + 'stages.tsv');
  AddMessage(Format('FO4AP: %d quests, %d stage rows written to %s',
    [slQuests.Count - 1, slStages.Count - 1, outDir]));

  slQuests.Free;
  slStages.Free;
  Result := 0;
end;

end.
