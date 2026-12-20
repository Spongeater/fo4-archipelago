{
  FO4AP_ApplyStoryGates: add "the player holds <item>" conditions to FO4Archipelago.esp, so quest steps that
  the base game never ties to a story item wait until the item is in the player's inventory. Used for the
  Courser Chip (phase 6d): the DLL takes a picked-up chip back until the multiworld sends it, and these
  conditions make the decode wait for it. Phase 6h adds the Beryllium Agitator hand-overs, the Silver Shroud
  costume token for Kent, and Green Paint for every colour of the Wall.
  Far Harbor's story items (Avery's Locket, the Wind Turbine Code) go into FO4Archipelago - Far Harbor.esp, so
  the base ESP never needs the DLC. Without that ESP or DLCCoast.esm loaded, only the base game gates are made.

  Each gate names a record of the current master (Fallout4.esm, then DLCCoast.esm), the part of it to gate, and the item:
    TERM  a menu entry, chosen by its Item ID (ITID)
    SCEN  a phase, chosen by its name (NAM0); the phase's start conditions are gated
    INFO  a dialogue line; its own conditions are gated
    MESG  the menu buttons whose conditions already ask for a given item (the other ways through) are gated
  The winning copy of the record (for example UFO4P's) is copied into FO4Archipelago.esp as an override, and
  the condition GetItemCount(item) >= 1 on PlayerRef is added with AND to the existing ones. Bethesda
  conditions bind OR tighter than AND, so "A OR B OR C AND new" means "(A OR B OR C) AND new". The OR flag
  on the last existing condition (meaningless while it was last) is cleared for that reason.

  Running it twice does not add a second copy: a gate whose condition is already there is skipped.

  Use: FO4Edit, load all plugins including FO4Archipelago.esp, right-click anywhere > Apply Script >
  FO4AP_ApplyStoryGates, then save FO4Archipelago.esp and FO4Archipelago - Far Harbor.esp (close FO4Edit and
  tick them) and copy them to the repo's esp/ folder, because `xmake install` copies the repo's ESPs over the
  ones in Data.
}
unit FO4AP_ApplyStoryGates;

const
  TargetPlugin = 'FO4Archipelago.esp';
  FarHarborPlugin = 'FO4Archipelago - Far Harbor.esp';
  ChipID = $06D0E8;  // MQ205_CourserChip (MISC, Fallout4.esm)
  // Phase 6h story items (Fallout4.esm):
  AgitatorID = $09A5D1;     // BoS303BerylliumAgitator (MISC)
  GreenPaintID = $01D95C;   // FFDiamondCity01GreenDONTPLACE "Green Paint" (MISC)
  BluePaintID = $01D95A;    // PaintCanBlue
  YellowPaintID = $01D95B;  // PaintCanYellow
  ShroudTokenID = $03450A;  // MS04_ShroudCostume "Silver Shroud Costume" (MISC, unused by the game: our token)
  // Far Harbor story items (DLCCoast.esm):
  LocketID = $01C702;       // DLC03MQ05AveryLocket "Avery's Locket" (MISC)
  TurbineCodeID = $034DF6;  // DLC03MQ06_WindFarmCode "Wind Turbine Code" (BOOK)

var
  esp, master: IInterface;  // the ESP being edited, and the plugin that owns the records and items of its gates
  added, skipped, problems: integer;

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

// A record of master by its local form ID. File-relative IDs carry the plugin's own index in its master list as
// the top byte, which is its master count (0 for Fallout4.esm, 1 for DLCCoast.esm).
function MasterRecord(localID: integer): IInterface;
begin
  Result := RecordByFormID(master, (MasterCount(master) shl 24) or localID, True);
end;

// The override of a record of master in esp, copied from the winning copy if not there yet.
function OverrideInEsp(localID: integer; sig: string): IInterface;
var
  rec, win: IInterface;
  i: integer;
begin
  Result := nil;
  rec := MasterRecord(localID);
  if not Assigned(rec) or (Signature(rec) <> sig) or not Equals(GetFile(MasterOrSelf(rec)), master) then begin
    Inc(problems);
    AddMessage('FO4AP: PROBLEM: no ' + sig + ' record ' + IntToHex(localID, 6) + ' in ' + GetFileName(master));
    Exit;
  end;
  // Already overridden in our ESP?
  for i := 0 to Pred(OverrideCount(rec)) do
    if SameText(GetFileName(GetFile(OverrideByIndex(rec, i))), GetFileName(esp)) then begin
      Result := OverrideByIndex(rec, i);
      Exit;
    end;
  win := WinningOverride(rec);
  AddMasterIfMissing(esp, 'Fallout4.esm');
  AddMasterIfMissing(esp, GetFileName(master));
  AddMasterIfMissing(esp, GetFileName(GetFile(win)));
  Result := wbCopyElementToFile(win, esp, False, True);
  AddMessage('FO4AP: ' + Name(Result) + ' copied from ' + GetFileName(GetFile(win)));
end;

// True if the condition list already has GetItemCount(item) >= 1.
function HasGate(conds: IInterface; itemID: integer): boolean;
var
  i: integer;
  ctda: IInterface;
begin
  Result := False;
  for i := 0 to Pred(ElementCount(conds)) do begin
    ctda := ElementBySignature(ElementByIndex(conds, i), 'CTDA');
    if (GetElementEditValues(ctda, 'Function') = 'GetItemCount') and
       ((GetElementNativeValues(ctda, 'Parameter #1') and $00FFFFFF) = itemID) then begin
      Result := True;
      Exit;
    end;
  end;
end;

// One condition as text, for the log.
function DumpCTDA(ctda: IInterface): string;
begin
  Result := GetElementEditValues(ctda, 'Function') + '(' + GetElementEditValues(ctda, 'Parameter #1') + ') ' +
    GetElementEditValues(ctda, 'Type') + ' ' + GetElementEditValues(ctda, 'Comparison Value') +
    ' on ' + GetElementEditValues(ctda, 'Run On') + ' ' + GetElementEditValues(ctda, 'Reference');
end;

// Append GetItemCount(item) >= 1 on PlayerRef with AND.
procedure AddGate(conds: IInterface; itemID: integer; what: string);
var
  cond, ctda, last, item: IInterface;
  n: integer;
begin
  item := MasterRecord(itemID);
  if not Assigned(item) then begin
    AddMessage('FO4AP: PROBLEM: ' + what + ': no item ' + IntToHex(itemID, 6) + ' in ' + GetFileName(master));
    Inc(problems);
    Exit;
  end;
  if HasGate(conds, itemID) then begin
    AddMessage('FO4AP: ' + what + ': already gated');
    Inc(skipped);
    Exit;
  end;
  n := ElementCount(conds);
  if n > 0 then begin
    // Clear the OR flag (bit 0 of Type) on the last existing condition: it now joins the new one with AND.
    last := ElementBySignature(ElementByIndex(conds, n - 1), 'CTDA');
    SetElementNativeValues(last, 'Type', GetElementNativeValues(last, 'Type') and $FE);
  end;
  cond := ElementAssign(conds, HighInteger, nil, False);
  ctda := ElementBySignature(cond, 'CTDA');
  SetElementNativeValues(ctda, 'Type', $60);  // compare "greater than or equal to" (bits 5-7 = 3), AND
  SetElementEditValues(ctda, 'Function', 'GetItemCount');
  // As text, a form reference is the load-order ID; xEdit turns it into the ID this plugin stores.
  SetElementEditValues(ctda, 'Parameter #1', IntToHex(GetLoadOrderFormID(item), 8));
  if not Equals(MasterOrSelf(LinksTo(ElementByName(ctda, 'Parameter #1'))), MasterOrSelf(item)) then begin
    AddMessage('FO4AP: PROBLEM: ' + what + ': the condition does not point at ' + Name(item));
    Inc(problems);
  end;
  SetElementNativeValues(ctda, 'Comparison Value', 1.0);
  SetElementEditValues(ctda, 'Run On', 'Reference');
  SetElementNativeValues(ctda, 'Reference', $14);  // PlayerRef
  AddMessage('FO4AP: ' + what + ': added ' + DumpCTDA(ctda));
  Inc(added);
end;

// Gate a terminal menu entry, chosen by its Item ID.
procedure GateTerminalItem(localID, itemID, gateItem: integer);
var
  term, items, item, conds: IInterface;
  i: integer;
begin
  term := OverrideInEsp(localID, 'TERM');
  if not Assigned(term) then Exit;
  items := ElementByName(term, 'Menu Items');
  for i := 0 to Pred(ElementCount(items)) do begin
    item := ElementByIndex(items, i);
    if GetElementNativeValues(item, 'ITID') <> itemID then Continue;
    conds := ElementByName(item, 'Conditions');
    if not Assigned(conds) then
      conds := Add(item, 'Conditions', True);
    AddGate(conds, gateItem, Format('%s menu item %d', [EditorID(term), itemID]));
    Exit;
  end;
  AddMessage(Format('FO4AP: %s has no menu item %d', [EditorID(term), itemID]));
end;

// Gate a scene phase's start conditions, chosen by the phase name.
procedure GateScenePhase(localID: integer; phaseName: string; gateItem: integer);
var
  scen, phases, phase, start, conds: IInterface;
  i: integer;
begin
  scen := OverrideInEsp(localID, 'SCEN');
  if not Assigned(scen) then Exit;
  phases := ElementByName(scen, 'Phases');
  for i := 0 to Pred(ElementCount(phases)) do begin
    phase := ElementByIndex(phases, i);
    if GetElementEditValues(phase, 'NAM0') <> phaseName then Continue;
    start := ElementByName(phase, 'Start Conditions');
    if not Assigned(start) then
      start := Add(phase, 'Start Conditions', True);
    conds := ElementByName(start, 'Conditions');
    if not Assigned(conds) then
      conds := Add(start, 'Conditions', True);
    AddGate(conds, gateItem, Format('%s phase "%s"', [EditorID(scen), phaseName]));
    Exit;
  end;
  AddMessage(Format('FO4AP: %s has no phase named "%s"', [EditorID(scen), phaseName]));
end;

// Gate every menu button of a message whose conditions ask for ifItem (GetItemCount), e.g. the other paints.
procedure GateMessageButtons(localID, ifItem, gateItem: integer);
var
  mesg, buttons, button, conds: IInterface;
  i, n: integer;
begin
  mesg := OverrideInEsp(localID, 'MESG');
  if not Assigned(mesg) then Exit;
  buttons := ElementByName(mesg, 'Menu Buttons');
  n := 0;
  for i := 0 to Pred(ElementCount(buttons)) do begin
    button := ElementByIndex(buttons, i);
    conds := ElementByName(button, 'Conditions');
    if not Assigned(conds) or not HasGate(conds, ifItem) then Continue;
    AddGate(conds, gateItem, EditorID(mesg) + ' button "' + GetElementEditValues(button, 'ITXT') + '"');
    Inc(n);
  end;
  if n = 0 then
    AddMessage(Format('FO4AP: %s has no button asking for %.6x', [EditorID(mesg), ifItem]));
end;

// Gate a dialogue line's own conditions.
procedure GateInfo(localID, gateItem: integer);
var
  info, conds: IInterface;
begin
  info := OverrideInEsp(localID, 'INFO');
  if not Assigned(info) then Exit;
  conds := ElementByName(info, 'Conditions');
  if not Assigned(conds) then
    conds := Add(info, 'Conditions', True);
  AddGate(conds, gateItem, Format('dialogue line %.6x', [localID]));
end;

// Far Harbor's gates, in its own ESP.
procedure ApplyFarHarbor;
begin
  esp := FindFile(FarHarborPlugin);
  master := FindFile('DLCCoast.esm');
  if not Assigned(esp) or not Assigned(master) then begin
    AddMessage('FO4AP: ' + FarHarborPlugin + ' or DLCCoast.esm is not loaded: Far Harbor gates skipped');
    Exit;
  end;
  // The Way Life Should Be: the three lines that open every way on from the grave.
  GateInfo($01D269, LocketID);  // Captain Avery's greeting once the grave was dug up ("Nice to see you again.")
  GateInfo($01D215, LocketID);  // to Allen Lee: "DiMA killed Captain Avery. And replaced her with a synth."
  GateInfo($048D3C, LocketID);  // to DiMA: "Your memories led me to a grave site. ..."
  // Wind Farm Maintenance, Turbine 003: the kill switch entry.
  GateTerminalItem($01FEC5, 4, TurbineCodeID);
  // Copying a winning record adds its plugin (for example UFO4P) as a master; drop the ones not used.
  CleanMasters(esp);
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

  // --- The gates (data). Add a line per gate. ---
  // Railroad hostile or destroyed: Tinker Tom's terminal, entry "Decoding Institute Tech" (runs MQ206 stage 70).
  GateTerminalItem($0C9B16, 2, ChipID);
  // Meeting Desdemona with MQ206 running: the phase that starts the chip scene (which sets MQ206 stage 40).
  GateScenePhase($06E450, 'Jump to Courser Chip if we''re on that quest', ChipID);
  // Already a Railroad member: Desdemona's line that opens the hand-over ("I have a report here...").
  GateInfo($0B267A, ChipID);

  // Painting the Town: every wall colour needs the Green Paint (the green option already asks for it).
  GateMessageButtons($01DB75, BluePaintID, GreenPaintID);
  GateMessageButtons($01DB75, YellowPaintID, GreenPaintID);
  // The Silver Shroud: Kent's "There she is! ... The Silver Shroud costume herself." (the costume hand-over).
  GateInfo($02A510, ShroudTokenID);
  // Spoils of War: Ingram's greeting after Mass Fusion, and the player's report "I was able to keep the
  // Institute from getting their hands on the Beryllium Agitator."
  GateInfo($15D2D9, AgitatorID);
  GateInfo($162A3F, AgitatorID);
  // Mass Fusion (Institute): the player's report to Doctor Filmore after the reactor.
  GateInfo($192E39, AgitatorID);

  ApplyFarHarbor;

  // IntToStr, not Format: xEdit's script engine rejects these globals as %d arguments.
  AddMessage('FO4AP: ' + IntToStr(added) + ' gate(s) added, ' + IntToStr(skipped) + ' already there, ' +
    IntToStr(problems) + ' problem(s). Save ' +
    TargetPlugin + ' and ' + FarHarborPlugin + ' and copy them to the repo''s esp/ folder.');
end;

end.
