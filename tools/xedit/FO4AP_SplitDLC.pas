{
  FO4AP_SplitDLC: move everything in FO4Archipelago.esp that points into a DLC into a small ESP for that DLC
  (phase 8h), so FO4Archipelago.esp needs only Fallout4.esm.

  Why: an override copied from the winning record carries the DLC's edits. For example Far Harbor and
  Nuka-World add ranks to some vanilla perks by changing the last rank's Next Perk (NNAM), and the Unofficial
  Patch's Mysterious Stranger rank 3 has a Nuka-World condition. Those references made the DLC masters.

  For each override in FO4Archipelago.esp with a field (at any depth) that links to a record of a DLC:
    1. the override, as it is now, is copied into that DLC's ESP ("FO4Archipelago - Far Harbor.esp", ...),
       which is ESL-flagged and masters Fallout4.esm, the DLC and FO4Archipelago.esp. With the DLC installed,
       it loads after FO4Archipelago.esp and puts the DLC's values back;
    2. in FO4Archipelago.esp, each top-level field holding such a link (for example NNAM, or the whole
       Conditions list) is replaced with the Fallout4.esm record's copy of it, or removed if Fallout4.esm has none.
  Then unused masters are removed from FO4Archipelago.esp. Running it again finds nothing more to do.

  A record that links into two different DLC is reported and left alone (it would need both masters).

  Use: copy this file into FO4Edit's "Edit Scripts" folder. Load all plugins including FO4Archipelago.esp,
  right-click anywhere > Apply Script > FO4AP_SplitDLC. Save FO4Archipelago.esp and the new DLC ESPs, then copy
  all of them to the repo's esp/ folder. python -m unittest tools.tests.test_esp_story checks the result.
}
unit FO4AP_SplitDLC;

const
  TargetPlugin = 'FO4Archipelago.esp';

var
  esp: IInterface;
  dlcFiles, dlcEsps: TStringList;  // DLC master -> our ESP for it (same index)
  hits: TStringList;               // top-level field names found in the current record
  hitDlc: string;                  // the DLC they link into ('' none, '*' more than one)
  moved, reverted, skipped: integer;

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

// The child of the record that contains e (for a condition parameter: the whole Conditions list).
function TopField(e: IInterface): IInterface;
begin
  Result := e;
  while Assigned(GetContainer(Result)) and (ElementType(GetContainer(Result)) <> etMainRecord) do
    Result := GetContainer(Result);
end;

// Look through every field of e, at any depth, for links into a DLC; remember the top-level field names.
procedure Scan(e: IInterface);
var
  i, d: integer;
  child, target: IInterface;
  owner: string;
begin
  for i := 0 to Pred(ElementCount(e)) do begin
    child := ElementByIndex(e, i);
    target := LinksTo(child);
    if Assigned(target) then begin
      owner := GetFileName(GetFile(MasterOrSelf(target)));
      d := dlcFiles.IndexOf(owner);
      if d >= 0 then begin
        if hits.IndexOf(Name(TopField(child))) < 0 then
          hits.Add(Name(TopField(child)));
        if hitDlc = '' then
          hitDlc := owner
        else if not SameText(hitDlc, owner) then
          hitDlc := '*';
      end;
    end;
    Scan(child);
  end;
end;

function DlcEsp(dlcMaster: string): IInterface;
var
  name: string;
begin
  name := dlcEsps[dlcFiles.IndexOf(dlcMaster)];
  Result := FindFile(name);
  if not Assigned(Result) then begin
    Result := AddNewFileName(name, True);  // True: ESL-flagged; it only holds overrides, no new records
    AddMessage('FO4AP: created ' + name);
  end;
  AddMasterIfMissing(Result, 'Fallout4.esm');
  AddMasterIfMissing(Result, dlcMaster);
  AddMasterIfMissing(Result, TargetPlugin);
end;

procedure Split(rec: IInterface);
var
  i: integer;
  vanilla, field, src: IInterface;
begin
  // 1. The DLC ESP gets the override as it is now, DLC values included.
  wbCopyElementToFile(rec, DlcEsp(hitDlc), False, True);
  Inc(moved);
  // 2. FO4Archipelago.esp gets Fallout4.esm's copy of each field that linked into the DLC.
  vanilla := MasterOrSelf(rec);
  for i := 0 to Pred(hits.Count) do begin
    field := ElementByName(rec, hits[i]);
    src := ElementByName(vanilla, hits[i]);
    if Assigned(field) then
      RemoveElement(rec, field);
    if Assigned(src) then
      wbCopyElementToRecord(src, rec, False, True);
    Inc(reverted);
    AddMessage('FO4AP: ' + EditorID(rec) + ': ' + hits[i] + ' -> ' + GetFileName(GetFile(vanilla)) + '''s value; '
      + 'the DLC value moves to ' + dlcEsps[dlcFiles.IndexOf(hitDlc)]);
  end;
end;

function Initialize: integer;
var
  i: integer;
  rec: IInterface;
  todo: TList;
begin
  Result := 0;
  // xEdit's script engine leaves unset variables "empty", not 0, and IntToStr/Format reject that.
  moved := 0;
  reverted := 0;
  skipped := 0;
  esp := FindFile(TargetPlugin);
  if not Assigned(esp) then begin
    AddMessage('FO4AP: ' + TargetPlugin + ' is not loaded');
    Result := 1;
    Exit;
  end;
  dlcFiles := TStringList.Create;
  dlcEsps := TStringList.Create;
  hits := TStringList.Create;
  dlcFiles.Add('DLCCoast.esm');        dlcEsps.Add('FO4Archipelago - Far Harbor.esp');
  dlcFiles.Add('DLCNukaWorld.esm');    dlcEsps.Add('FO4Archipelago - Nuka-World.esp');
  dlcFiles.Add('DLCRobot.esm');        dlcEsps.Add('FO4Archipelago - Automatron.esp');
  dlcFiles.Add('DLCworkshop01.esm');   dlcEsps.Add('FO4Archipelago - Wasteland Workshop.esp');
  dlcFiles.Add('DLCworkshop02.esm');   dlcEsps.Add('FO4Archipelago - Contraptions Workshop.esp');
  dlcFiles.Add('DLCworkshop03.esm');   dlcEsps.Add('FO4Archipelago - Vault-Tec Workshop.esp');

  // Collect first: copying and editing while walking the file's records would shift the indexes.
  todo := TList.Create;
  for i := 0 to Pred(RecordCount(esp)) do begin
    rec := RecordByIndex(esp, i);
    if not IsMaster(rec) then  // an override; our own new records never link into a DLC by design
      todo.Add(TObject(rec));
  end;
  for i := 0 to Pred(todo.Count) do begin
    rec := ObjectToElement(todo[i]);
    hits.Clear;
    hitDlc := '';
    Scan(rec);
    if hitDlc = '*' then begin
      AddMessage('FO4AP: ' + EditorID(rec) + ' links into more than one DLC; left alone, fix it by hand');
      Inc(skipped);
    end else if hitDlc <> '' then
      Split(rec);
  end;
  todo.Free;

  CleanMasters(esp);
  AddMessage('FO4AP: ' + IntToStr(moved) + ' override(s) copied to DLC ESPs, ' + IntToStr(reverted)
    + ' field(s) set back to Fallout4.esm, ' + IntToStr(skipped) + ' skipped');
  AddMessage('FO4AP: masters of ' + TargetPlugin + ' now: ' + IntToStr(MasterCount(esp)) +
    ' (should be 1, Fallout4.esm). Save every changed plugin and copy them to the repo''s esp/ folder.');
end;

function Finalize: integer;
begin
  dlcFiles.Free;
  dlcEsps.Free;
  hits.Free;
  Result := 0;
end;

end.
