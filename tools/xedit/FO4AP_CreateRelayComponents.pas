{
  FO4AP_CreateRelayComponents: the Molecular Relay recipes need an AP component instead of their rare junk
  (phase 6h). Creates three weightless MISC items in FO4Archipelago.esp at fixed form IDs (the data names them,
  data/items/story_items.json) and swaps them into the three Fallout4.esm recipes:

    Relay Dish      (workshop_co_MQ206RelayDish 0CEA7A):  Sensor Module          -> AP: Relay Dish Component     00C001
    Beam Emitter    (workshop_co_MQ206BeamEmitter 0CEA6F): Military-Grade Circuit -> AP: Beam Emitter Component   00C002
    Control Console (workshop_co_MQ206Console 0CEA7B):     Biometric Scanner      -> AP: Control Console Component 00C003

  Each component is a copy of the junk it replaces (same look), with no weight, no value, no scrap components
  and no keywords. The winning copy of each recipe (for example UFO4P's) is overridden; one of the component is
  needed. Running it again changes nothing more, except that it repairs a component link stored with the
  load-order index instead of the plugin's own index (an earlier version wrote that).

  Use: copy this file into FO4Edit's "Edit Scripts" folder. Load all plugins including FO4Archipelago.esp,
  right-click anywhere > Apply Script > FO4AP_CreateRelayComponents, save FO4Archipelago.esp (close FO4Edit
  and tick it), then copy it to the repo's esp/ folder.
}
unit FO4AP_CreateRelayComponents;

const
  TargetPlugin = 'FO4Archipelago.esp';

var
  esp, master: IInterface;
  created, swapped, problems: integer;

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
  AddMasterIfMissing(esp, 'Fallout4.esm');
  AddMasterIfMissing(esp, GetFileName(GetFile(win)));
  Result := wbCopyElementToFile(win, esp, False, True);
  AddMessage('FO4AP: ' + Name(Result) + ' copied from ' + GetFileName(GetFile(win)));
end;

// The component at its reserved ID, made from the junk it replaces if it is not there yet.
function EnsureComponent(newID: integer; edid, fullName: string; junk: IInterface): IInterface;
begin
  Result := OwnRecord(esp, newID);
  if Assigned(Result) then begin
    if (Signature(Result) <> 'MISC') or (EditorID(Result) <> edid) then begin
      AddMessage('FO4AP: ' + TargetPlugin + ':' + IntToHex(newID, 6) + ' is ' + Name(Result) + ', expected MISC ' + edid);
      Result := nil;
      Inc(problems);
    end;
    Exit;
  end;
  AddMasterIfMissing(esp, 'Fallout4.esm');
  AddMasterIfMissing(esp, GetFileName(GetFile(WinningOverride(junk))));
  Result := wbCopyElementToFile(WinningOverride(junk), esp, True, True);  // True: a new record, not an override
  SetEditorID(Result, edid);
  // Move it to the reserved ID: the data and the DLL name it by plugin + local ID.
  SetLoadOrderFormID(Result, (GetLoadOrderFileID(esp) shl 24) or newID);
  SetElementEditValues(Result, 'FULL', fullName);
  SetElementNativeValues(Result, 'DATA\Value', 0);
  SetElementNativeValues(Result, 'DATA\Weight', 0.0);
  RemoveElement(Result, 'CVPA');  // no scrap components: it cannot be broken down into junk
  RemoveElement(Result, 'KWDA');
  RemoveElement(Result, 'KSIZ');
  AddMessage('FO4AP: created ' + Name(Result) + ' (weight ' + GetElementEditValues(Result, 'DATA\Weight') + ')');
  Inc(created);
end;

procedure SwapComponent(recipeID, junkID, newID: integer; edid, fullName: string);
var
  junk, comp, recipe, comps, entry, linked: IInterface;
  i, fileID: integer;
  found: boolean;
begin
  junk := OwnRecord(master, junkID);
  if not Assigned(junk) then begin
    AddMessage('FO4AP: no Fallout4.esm record ' + IntToHex(junkID, 6));
    Inc(problems);
    Exit;
  end;
  comp := EnsureComponent(newID, edid, fullName, junk);
  if not Assigned(comp) then Exit;
  recipe := OwnRecord(master, recipeID);
  if not Assigned(recipe) then begin
    AddMessage('FO4AP: no Fallout4.esm recipe ' + IntToHex(recipeID, 6));
    Inc(problems);
    Exit;
  end;
  recipe := OverrideInEsp(recipe);
  comps := ElementByName(recipe, 'FVPA - Components');
  // Form IDs inside a record are stored relative to that plugin's master list (ours: index = master count),
  // not as load-order IDs, so convert before writing.
  fileID := LoadOrderFormIDtoFileFormID(GetFile(recipe), GetLoadOrderFormID(comp));
  found := False;
  for i := 0 to Pred(ElementCount(comps)) do begin
    entry := ElementByIndex(comps, i);
    linked := LinksTo(ElementByName(entry, 'Component'));
    if not (Equals(linked, junk) or Equals(linked, comp)) then Continue;
    found := True;
    if Equals(linked, comp) and (GetElementNativeValues(entry, 'Component') = fileID) then begin
      AddMessage('FO4AP: ' + EditorID(recipe) + ' already uses ' + edid);
      Break;
    end;
    SetElementNativeValues(entry, 'Component', fileID);
    SetElementNativeValues(entry, 'Count', 1);
    AddMessage('FO4AP: ' + EditorID(recipe) + ': component -> ' + GetElementEditValues(entry, 'Component') +
      ' x' + GetElementEditValues(entry, 'Count') + ' (stored as ' + IntToHex(fileID, 8) + ')');
    Inc(swapped);
    Break;
  end;
  if not found then begin
    AddMessage('FO4AP: ' + EditorID(recipe) + ' has no ' + EditorID(junk) + ' component');
    Inc(problems);
  end;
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
  SwapComponent($0CEA7A, $1ACC8E, $00C001, 'FO4AP_RelayDishComponent', 'AP: Relay Dish Component');
  SwapComponent($0CEA6F, $154AD2, $00C002, 'FO4AP_BeamEmitterComponent', 'AP: Beam Emitter Component');
  SwapComponent($0CEA7B, $154AD3, $00C003, 'FO4AP_ControlConsoleComponent', 'AP: Control Console Component');
  // IntToStr, not Format: xEdit's script engine rejects these globals as %d arguments.
  AddMessage('FO4AP: ' + IntToStr(created) + ' component(s) created, ' + IntToStr(swapped) + ' recipe(s) changed, ' +
    IntToStr(problems) + ' problem(s). Save ' + TargetPlugin + ' and copy it to the repo''s esp/ folder.');
end;

end.
