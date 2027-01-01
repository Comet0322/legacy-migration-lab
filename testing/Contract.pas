program Contract;
{$mode delphi}
uses Warehouse, SysUtils;
var
  Api: TWarehouse;
begin
  Api := TWarehouse.Create(ParamStr(1));
  try
    if ParamStr(4) = 'batch' then Api.Query('public.list_due', 'BAD', ParamStr(3))
    else if ParamStr(4) = 'procedure' then Api.Query('bad', ParamStr(2), ParamStr(3))
    else if ParamStr(4) = 'unknown' then Api.Send('bad', 42, 'due')
    else if not Api.Send('HoldItem', 42, 'due') then raise Exception.Create('unexpected response');
  finally
    Api.Free;
  end;
end.
