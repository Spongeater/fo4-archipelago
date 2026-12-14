{
  FO4AP_ExportObjects: export every BOOK, MISC, KEYM, GLOB, LVLI, FLST, OMOD, RACE, NPC_, NOTE, LCTN, PERK, ALCH, WEAP, AMMO, LVLN and WTHR record, every placed map marker
  (REFR of the MapMarker static) and every placed workshop (REFR with WorkshopScript attached),
  to one TSV file (reference only).

  FO4AP_objects.tsv  signature, plugin, local form ID, editor ID, name, winning plugin,
                     keywords, scripts, data

  Perk magazines are BOOK records, bobbleheads are MISC records. Keywords, attached scripts
  and the BOOK DNAM fields help confirm which records are collectibles. RACE records are the
  kill-count filters; NPC_ records (data = race) name unique targets such as Swan. NOTE records are
  holotapes; data holds their type and program fields, which mark the holotape games. LCTN records are
  locations (cleared checks); data names the parent location and the world map marker. For map markers,
  name is the marker's map name and data lists the Map Marker fields (type, flags). For workshops, name
  is the name of the ref's location (XLRL, else its cell's location) and data names the base object and cell.
  The placed-reference pass walks every record of every plugin, so the script takes a few minutes.
  PERK records feed perk_owned and perk gating; ALCH (chems, healing), WEAP (throwables), AMMO (ammo filler,
  unique weapons' rounds) and LVLN
  (leveled enemy lists for the spawn traps) and WTHR (the radiation storm trap) feed the item tables.
  KEYM records are keys (story items such as Kellogg's house key). GLOB records are globals (the perk
  globals FO4AP_ApplyPerkGates.pas creates in FO4Archipelago.esp; validate_forms.py checks their form IDs).
  LVLI (with its override name), FLST and OMOD records describe the unique weapons: the leveled list a
  unique comes from, its mod list and its mods.
  Only the record's original (master) copy defines plugin + local ID. Everything else comes
  from the winning override, so UFO4P edits are visible.
  Output is reference data for tools/validate_forms.py. It never becomes locations directly.

  Use: FO4Edit, load all plugins, right-click anywhere > Apply Script > FO4AP_ExportObjects.
  The file is written beside this script (Edit Scripts folder).
}
unit FO4AP_ExportObjects;

var
  slObjects: TStringList;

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

// Editor IDs of the record's keywords, comma separated.
function Keywords(rec: IInterface): string;
var
  kwda: IInterface;
  i: integer;
begin
  Result := '';
  kwda := ElementBySignature(rec, 'KWDA');
  if not Assigned(kwda) then Exit;
  for i := 0 to Pred(ElementCount(kwda)) do begin
    if Result <> '' then Result := Result + ',';
    Result := Result + EditorID(LinksTo(ElementByIndex(kwda, i)));
  end;
end;

// Names of the Papyrus scripts attached to the record, comma separated.
function Scripts(rec: IInterface): string;
var
  list: IInterface;
  i: integer;
begin
  Result := '';
  list := ElementByPath(rec, 'VMAD\Scripts');
  if not Assigned(list) then Exit;
  for i := 0 to Pred(ElementCount(list)) do begin
    if Result <> '' then Result := Result + ',';
    Result := Result + GetElementEditValues(ElementByIndex(list, i), 'scriptName');
  end;
end;

procedure ExportObject(master: IInterface);
var
  win: IInterface;
  data: string;
begin
  win := WinningOverride(master);
  if Signature(win) = 'BOOK' then
    data := DumpChildren(ElementBySignature(win, 'DNAM'))
  else if Signature(win) = 'NPC_' then
    data := 'Race=' + GetElementEditValues(win, 'RNAM')
  else if Signature(win) = 'RACE' then
    data := ''
  else if Signature(win) = 'LCTN' then
    // Parent location and world map marker (MNAM), both as "EDID [SIG:ID]" edit values.
    data := 'Parent=' + GetElementEditValues(win, 'PNAM') + '; Marker=' + GetElementEditValues(win, 'MNAM')
  else if Signature(win) = 'LVLN' then
    // Leveled actor list: entry count only; the spawn traps name the list itself.
    data := 'Entries=' + IntToStr(ElementCount(ElementByName(win, 'Leveled List Entries')))
  else if Signature(win) = 'LVLI' then
    // Leveled item list: the override name a unique weapon gets from it (ONAM) and its first entry.
    data := 'OverrideName=' + GetElementEditValues(win, 'ONAM') + '; Entries=' +
      IntToStr(ElementCount(ElementByName(win, 'Leveled List Entries'))) + '; First=' +
      GetElementEditValues(win, 'Leveled List Entries\Leveled List Entry\LVLO\Reference')
  else if Signature(win) = 'FLST' then
    data := 'Size=' + IntToStr(ElementCount(ElementByName(win, 'FormIDs')))
  else if Signature(win) = 'OMOD' then
    data := ''
  else if Signature(win) = 'NOTE' then
    data := 'DNAM=' + GetElementEditValues(win, 'DNAM') + '; PNAM=' + GetElementEditValues(win, 'PNAM') +
      '; SNAM=' + GetElementEditValues(win, 'SNAM')
  else
    data := DumpChildren(ElementBySignature(win, 'DATA'));

  // FixedFormID is file-relative; the low 24 bits are the local ID.
  slObjects.Add(
    Signature(master) + #9 +
    GetFileName(GetFile(master)) + #9 +
    IntToHex(FixedFormID(master) and $00FFFFFF, 6) + #9 +
    EditorID(master) + #9 +
    Clean(GetElementEditValues(win, 'FULL')) + #9 +
    GetFileName(GetFile(win)) + #9 +
    Keywords(win) + #9 +
    Scripts(win) + #9 +
    Clean(data));
end;

// A placed workshop: the location it belongs to, for its name.
procedure ExportWorkshop(rec: IInterface);
var
  win, cell, loc, base: IInterface;
begin
  win := WinningOverride(rec);
  base := LinksTo(ElementBySignature(win, 'NAME'));
  cell := LinksTo(ElementByPath(win, 'Cell'));
  loc := LinksTo(ElementBySignature(win, 'XLRL'));
  if not Assigned(loc) then
    loc := LinksTo(ElementBySignature(cell, 'XLCN'));
  slObjects.Add(
    'REFR' + #9 +
    GetFileName(GetFile(rec)) + #9 +
    IntToHex(FixedFormID(rec) and $00FFFFFF, 6) + #9 +
    EditorID(rec) + #9 +
    Clean(GetElementEditValues(loc, 'FULL')) + #9 +
    GetFileName(GetFile(win)) + #9 +
    'Workshop' + #9 +
    Scripts(win) + #9 +
    Clean('Base=' + GetElementEditValues(win, 'NAME') + '; BaseScripts=' + Scripts(WinningOverride(base)) +
      '; Location=' + EditorID(loc) + '; Cell=' + EditorID(cell)));
end;

// True if WorkshopScript is attached to the reference or its base object, or the base is a
// WorkshopWorkbench object (base-game settlement workbenches).
function IsWorkshop(win: IInterface): boolean;
var
  base: IInterface;
begin
  // FO4Edit can report the name in lower case (workshopscript), so compare upper-cased.
  Result := Pos('WORKSHOPSCRIPT', UpperCase(Scripts(win))) > 0;
  if Result then Exit;
  base := LinksTo(ElementBySignature(win, 'NAME'));
  if not Assigned(base) then Exit;
  // Base-game settlement workbenches use the WorkshopWorkbench base objects.
  Result := (Pos('WORKSHOPSCRIPT', UpperCase(Scripts(WinningOverride(base)))) > 0) or
    (Pos('WORKSHOPWORKBENCH', UpperCase(EditorID(base))) > 0);
end;

// Placed references: map markers (REFR whose base object is the MapMarker static, Fallout4.esm 0x10)
// and workshops (REFR whose own or base object's scripts include WorkshopScript; pseudo-keyword "Workshop").
procedure ExportPlacedRefs(f: IInterface);
var
  i: integer;
  rec, win, mm: IInterface;
begin
  for i := 0 to Pred(RecordCount(f)) do begin
    rec := RecordByIndex(f, i);
    if Signature(rec) <> 'REFR' then Continue;
    if not IsMaster(rec) then Continue;
    if IsWorkshop(WinningOverride(rec)) then begin
      ExportWorkshop(rec);
      Continue;
    end;
    if Pos('[STAT:00000010]', GetElementEditValues(rec, 'NAME')) = 0 then Continue;
    win := WinningOverride(rec);
    mm := ElementByName(win, 'Map Marker');
    slObjects.Add(
      'REFR' + #9 +
      GetFileName(GetFile(rec)) + #9 +
      IntToHex(FixedFormID(rec) and $00FFFFFF, 6) + #9 +
      EditorID(rec) + #9 +
      Clean(GetElementEditValues(mm, 'FULL')) + #9 +
      GetFileName(GetFile(win)) + #9 +
      '' + #9 +
      '' + #9 +
      Clean(DumpChildren(mm)));
  end;
end;

procedure ExportGroup(f: IInterface; sig: string);
var
  grp, rec: IInterface;
  j: integer;
begin
  grp := GroupBySignature(f, sig);
  for j := 0 to Pred(ElementCount(grp)) do begin
    rec := ElementByIndex(grp, j);
    // Only originals; overrides are reached through WinningOverride.
    if Signature(rec) = sig then
      if IsMaster(rec) then
        ExportObject(rec);
  end;
end;

function Initialize: integer;
var
  i: integer;
  f: IInterface;
begin
  slObjects := TStringList.Create;
  slObjects.Add('signature'#9'plugin'#9'local_id'#9'edid'#9'name'#9'winning_plugin'#9'keywords'#9'scripts'#9'data');

  for i := 0 to Pred(FileCount) do begin
    f := FileByIndex(i);
    ExportGroup(f, 'BOOK');
    ExportGroup(f, 'MISC');
    ExportGroup(f, 'KEYM');
    ExportGroup(f, 'RACE');
    ExportGroup(f, 'NPC_');
    ExportGroup(f, 'NOTE');
    ExportGroup(f, 'LCTN');
    ExportGroup(f, 'PERK');
    ExportGroup(f, 'ALCH');
    ExportGroup(f, 'WEAP');
    ExportGroup(f, 'LVLN');
    ExportGroup(f, 'WTHR');
    ExportGroup(f, 'AMMO');
    ExportGroup(f, 'GLOB');
    ExportGroup(f, 'LVLI');
    ExportGroup(f, 'FLST');
    ExportGroup(f, 'OMOD');
    ExportPlacedRefs(f);
  end;

  // Written beside this script, like FO4AP_ExportQuests.
  slObjects.SaveToFile(ScriptsPath + 'FO4AP_objects.tsv');
  AddMessage(Format('FO4AP: %d BOOK, MISC, KEYM, GLOB, LVLI, FLST, OMOD, RACE, NPC_, NOTE, LCTN, PERK, ALCH, WEAP, LVLN, WTHR, AMMO, map marker and workshop records written to %s',
    [slObjects.Count - 1, ScriptsPath]));

  slObjects.Free;
  Result := 0;
end;

end.
