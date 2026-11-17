{
  FO4AP_ExportForms: dump a list of Fallout4.esm records in full, with what refers to each one, to one TSV
  (reference only). Used to research records the object export does not cover, starting with the unique
  weapons (phase 6g): whether each is a weapon (WEAP), a leveled list (LVLI) or a placed reference, which
  mods it carries, and where it is placed or handed out.

  FO4AP_forms.tsv  local_id, signature, plugin, editor ID, path, value
    One row per field of the winning copy (path = value), then one row per referring record:
    path "REFERENCED BY", value = that record (signature, editor ID, name, plugin).

  Records: the Fallout4.esm local form IDs in FormIDs below.
  Needs reference info: wait until "Background Loader: finished" after loading.
  Use: FO4Edit, load all plugins, right-click anywhere > Apply Script > FO4AP_ExportForms.
  The file is written beside this script (Edit Scripts folder).
}
unit FO4AP_ExportForms;

const
  // Base-game unique weapons, from the wiki's Unique Weapons page (data/dump/wiki).
  FormIDs = '226438,0FF995,1F252E,21A53E,23E5EC,188A6E,171B2B,225969,0DC8E7,225AE9,1F61E9,225ABE,248387,22537B,' +
    '183FCD,065DEC,0E942B,1F61E4,225AC1,22576D,225771,2266FB,1F61E2,1F61E7,1F61E5,22595F,221235,23E5EE,1ABC92,' +
    '1ABC93,22B604,225963,1F2674,225967,238734,1B28F7,1F61E3,225ABC,225AE7,22B603,1F2675,225ABA,1F61E6,225965,' +
    '1F0860,2266FC,' +
    // The quests whose script data holds each unique's mod list: CustomItemQuest, AspirationalItems (vendors).
    '22576B,1F2673';

var
  slOut: TStringList;

function Clean(s: string): string;
begin
  s := StringReplace(s, #9, ' ', [rfReplaceAll]);
  s := StringReplace(s, #13, ' ', [rfReplaceAll]);
  Result := StringReplace(s, #10, ' ', [rfReplaceAll]);
end;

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

procedure DumpLeaves(e: IInterface; id: string; rec: IInterface);
var
  i: integer;
begin
  if ElementCount(e) = 0 then begin
    // Skip bulky fields that tell us nothing here.
    if Pos('MODT', Path(e)) > 0 then Exit;
    slOut.Add(id + #9 + Signature(rec) + #9 + GetFileName(GetFile(rec)) + #9 + EditorID(rec) + #9 +
      Clean(Path(e)) + #9 + Clean(GetEditValue(e)));
    Exit;
  end;
  for i := 0 to Pred(ElementCount(e)) do
    DumpLeaves(ElementByIndex(e, i), id, rec);
end;

procedure ExportRecord(rec: IInterface; id: string);
var
  i: integer;
  win, ref: IInterface;
begin
  win := WinningOverride(rec);
  DumpLeaves(win, id, win);
  for i := 0 to Pred(ReferencedByCount(rec)) do begin
    ref := ReferencedByIndex(rec, i);
    slOut.Add(id + #9 + Signature(rec) + #9 + GetFileName(GetFile(win)) + #9 + EditorID(rec) + #9 +
      'REFERENCED BY' + #9 + Clean(Signature(ref) + ' ' + EditorID(ref) + ' "' + GetElementEditValues(ref, 'FULL') +
      '" [' + IntToHex(FixedFormID(MasterOrSelf(ref)) and $00FFFFFF, 6) + '] in ' + GetFileName(GetFile(ref))));
  end;
end;

function Initialize: integer;
var
  ids: TStringList;
  master, rec: IInterface;
  j: integer;
begin
  Result := 0;
  slOut := TStringList.Create;
  slOut.Add('local_id'#9'signature'#9'plugin'#9'edid'#9'path'#9'value');
  ids := TStringList.Create;
  ids.CommaText := FormIDs;
  master := FindFile('Fallout4.esm');
  for j := 0 to Pred(ids.Count) do begin
    rec := RecordByFormID(master, StrToInt('$' + ids[j]), True);
    if Assigned(rec) then
      ExportRecord(rec, ids[j])
    else
      slOut.Add(ids[j] + #9 + '' + #9 + '' + #9 + '' + #9 + 'MISSING' + #9 + 'no Fallout4.esm record');
  end;
  slOut.SaveToFile(ScriptsPath + 'FO4AP_forms.tsv');
  AddMessage(Format('FO4AP: %d records, %d rows written to %sFO4AP_forms.tsv', [ids.Count, slOut.Count - 1, ScriptsPath]));
  ids.Free;
  slOut.Free;
end;

end.
