unit Warehouse;
{$mode delphi}
interface
uses SysUtils, Classes, fpjson, jsonparser;
type
  TWarehouse = class
  private
    Calls, Replies: Text;
    Results: TJSONArray;
    function Call(const Kind, Name: string; Params: TJSONObject): TJSONData;
  public
    constructor Create(const Path: string);
    destructor Destroy; override;
    function Query(const Name, Batch, AtTime: string): TJSONArray;
    function Send(const Name: string; ItemId: Integer; const Reason: string): Boolean;
  end;

implementation
constructor TWarehouse.Create(const Path: string);
begin
  inherited Create;
  Results := TJSONArray.Create;
  AssignFile(Calls, Path + '.calls');
  Rewrite(Calls);
  AssignFile(Replies, Path + '.replies');
  Reset(Replies);
end;

destructor TWarehouse.Destroy;
begin
  Results.Free;
  if TextRec(Calls).Mode = fmOutput then CloseFile(Calls);
  if TextRec(Replies).Mode = fmInput then CloseFile(Replies);
  inherited;
end;

function TWarehouse.Call(const Kind, Name: string; Params: TJSONObject): TJSONData;
var Request, Reply: TJSONObject;
    Line: string;
begin
  Request := TJSONObject.Create(['kind', Kind, 'name', Name, 'parameters', Params]);
  try
    WriteLn(Calls, Request.AsJSON);
    Flush(Calls);
    ReadLn(Replies, Line);
    Reply := GetJSON(Line) as TJSONObject;
    try
      if Reply.Find('error') <> nil then raise Exception.Create(Reply.Strings['error']);
      Result := Reply.Find('result').Clone;
      Results.Add(Result);
    finally
      Reply.Free;
    end;
  finally
    Request.Free;
  end;
end;

function TWarehouse.Query(const Name, Batch, AtTime: string): TJSONArray;
begin
  Result := Call('query', Name, TJSONObject.Create(['batch', Batch, 'at_time', AtTime])) as TJSONArray;
end;

function TWarehouse.Send(const Name: string; ItemId: Integer; const Reason: string): Boolean;
var Response: TJSONObject;
begin
  Response := Call('tx', Name, TJSONObject.Create(['item_id', ItemId, 'reason', Reason])) as TJSONObject;
  Result := Response.Booleans['success'];
end;
end.
