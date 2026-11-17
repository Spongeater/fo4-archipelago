{
  FO4AP_ExportReferences: for a short list of story items, export every record that refers to them,
  to one TSV file (reference only). Used to plan the phase 6 story-item stubs: where the item comes from
  (container, NPC inventory, quest alias, script property, placed reference) and what checks for it
  (conditions such as GetItemCount or GetIsID on dialogue, quest stages, packages).

  FO4AP_references.tsv  target, signature, plugin, local form ID, editor ID, name, path, context

  One row per place inside the referring record that links to the target:
    path     where in the record the link sits (for example "Conditions\Condition\CTDA\Parameter #1")
    context  the fields around it: for a condition its function, comparison and value; for dialogue (INFO)
             also the topic, its quest and the first line of the response.
  The referring record is read in every plugin that has a copy (the original and each override), so a
  UFO4P edit shows as its own row.

  Targets: the editor IDs in TargetEDIDs, plus every key (KEYM) whose name contains "Kellogg".

  Needs reference info: FO4Edit builds it after loading (wait until "Background Loader: finished").
  Use: FO4Edit, load all plugins, right-click anywhere > Apply Script > FO4AP_ExportReferences.
  The file is written beside this script (Edit Scripts folder).
}
unit FO4AP_ExportReferences;

const
  // Story items to look up. Add editor IDs here; keys are also found by name below.
  TargetEDIDs = 'MQ205_CourserChip,MQ206CourserChipHolotape';
  KeyNamePart = 'Kellogg';

var
  slOut: TStringList;

function Clean(s: string): string;
begin
  s := StringReplace(s, #9, ' ', [rfReplaceAll]);
  s := StringReplace(s, #13, ' ', [rfReplaceAll]);
  Result := StringReplace(s, #10, ' ', [rfReplaceAll]);
end;

// "name=value; name=value" for every child of an element.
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

// Extra context for a dialogue line: its topic, the topic's quest and the first response text.
function InfoContext(rec: IInterface): string;
var
  dial: IInterface;
begin
  Result := '';
  dial := ChildrenOf(GetContainer(rec));  // an INFO sits in its topic's child group
  if Assigned(dial) then
    Result := 'Topic=' + EditorID(dial) + '; Quest=' + GetElementEditValues(dial, 'QNAM') + '; ';
  Result := Result + 'Response=' + GetElementEditValues(rec, 'Responses\Response\NAM1');
end;

// Walk every element of a record; add a row for each one that links to the target.
procedure Scan(e, rec, target: IInterface; targetName: string);
var
  i: integer;
  linked, holder: IInterface;
  context: string;
begin
  linked := LinksTo(e);
  if Assigned(linked) then
    if GetLoadOrderFormID(linked) = GetLoadOrderFormID(target) then begin
      holder := GetContainer(e);
      context := DumpChildren(holder);
      if Signature(rec) = 'INFO' then
        context := InfoContext(rec) + ' | ' + context;
      if Length(context) > 600 then
        context := Copy(context, 1, 600) + '...';
      slOut.Add(
        targetName + #9 +
        Signature(rec) + #9 +
        GetFileName(GetFile(rec)) + #9 +
        IntToHex(FixedFormID(MasterOrSelf(rec)) and $00FFFFFF, 6) + #9 +
        EditorID(rec) + #9 +
        Clean(GetElementEditValues(rec, 'FULL')) + #9 +
        Clean(Path(e)) + #9 +
        Clean(context));
    end;
  for i := 0 to Pred(ElementCount(e)) do
    Scan(ElementByIndex(e, i), rec, target, targetName);
end;

procedure ExportTarget(target: IInterface);
var
  i, before: integer;
  ref: IInterface;
  targetName: string;
begin
  targetName := EditorID(target) + ' [' + Signature(target) + ':' + IntToHex(FixedFormID(target) and $00FFFFFF, 6) + ']';
  before := slOut.Count;
  for i := 0 to Pred(ReferencedByCount(target)) do begin
    ref := ReferencedByIndex(target, i);
    Scan(ref, ref, target, targetName);
  end;
  AddMessage(Format('FO4AP: %s: %d referring record(s), %d link(s)',
    [targetName, ReferencedByCount(target), slOut.Count - before]));
end;

function Initialize: integer;
var
  i, j: integer;
  f, grp, rec: IInterface;
  edids: TStringList;
begin
  slOut := TStringList.Create;
  slOut.Add('target'#9'signature'#9'plugin'#9'local_id'#9'edid'#9'name'#9'path'#9'context');
  edids := TStringList.Create;
  edids.CommaText := TargetEDIDs;

  for i := 0 to Pred(FileCount) do begin
    f := FileByIndex(i);
    // Targets by editor ID (originals only; overrides share the same reference list).
    for j := 0 to Pred(edids.Count) do begin
      rec := MainRecordByEditorID(GroupBySignature(f, 'MISC'), edids[j]);
      if not Assigned(rec) then
        rec := MainRecordByEditorID(GroupBySignature(f, 'NOTE'), edids[j]);
      if Assigned(rec) then
        if IsMaster(rec) then
          ExportTarget(rec);
    end;
    // Keys by name.
    grp := GroupBySignature(f, 'KEYM');
    for j := 0 to Pred(ElementCount(grp)) do begin
      rec := ElementByIndex(grp, j);
      if Signature(rec) <> 'KEYM' then Continue;
      if not IsMaster(rec) then Continue;
      if Pos(LowerCase(KeyNamePart), LowerCase(GetElementEditValues(WinningOverride(rec), 'FULL') + ' ' + EditorID(rec))) > 0 then
        ExportTarget(rec);
    end;
  end;

  slOut.SaveToFile(ScriptsPath + 'FO4AP_references.tsv');
  AddMessage(Format('FO4AP: %d reference rows written to %sFO4AP_references.tsv', [slOut.Count - 1, ScriptsPath]));
  edids.Free;
  slOut.Free;
  Result := 0;
end;

end.
