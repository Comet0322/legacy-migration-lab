program SimpleTransaction;
{$mode delphi}
uses Warehouse, fpjson, SysUtils;
var
  Api: TWarehouse;
  Rows: TJSONArray;
  Item: TJSONObject;
  I, Id: Integer;
begin
  Api := TWarehouse.Create(ParamStr(1));
  try
    Rows := Api.Query('public.list_due', ParamStr(2), ParamStr(3));
    for I := 0 to Rows.Count - 1 do
    begin
      Item := Rows.Objects[I];
      Id := Item.Integers['item_id'];
      if Item.Nulls['bin'] then
        Api.Send('HoldItem', Id, 'unplaced')
      else if Item.Booleans['held'] then
        Api.Send('ReleaseItem', Id, 'placed')
      else
        Api.Send('HoldItem', Id, 'due');
    end;
  finally
    Api.Free;
  end;
end.
