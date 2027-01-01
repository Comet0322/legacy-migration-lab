using System.Text.Json;

IWarehouse api = new Warehouse(args[0]);
string mode = args[3];
if (mode == "timeout") Thread.Sleep(60000);
if (mode == "exit") return 17;
if (mode == "exception") throw new Exception("test exception");
if (mode == "silent") return 0;
var rows = api.Query(mode == "procedure" ? "bad" : "public.list_due",
    mode == "batch" ? "BAD" : args[1], args[2]).EnumerateArray().ToList();
if (mode == "order") rows.Reverse();
foreach (var row in rows)
{
    int id = row.GetProperty("item_id").GetInt32();
    bool missing = row.GetProperty("bin").ValueKind == JsonValueKind.Null;
    bool release = !missing && row.GetProperty("held").GetBoolean();
    string tx = release ? "ReleaseItem" : "HoldItem";
    string reason = missing ? "unplaced" : release ? "placed" : "due";
    if (mode == "missing") continue;
    api.Send(mode == "unknown" ? "bad" : tx, id, mode == "parameter" ? "bad" : reason);
    if (mode == "extra") api.Send(tx, id, reason);
}
if (mode == "protocol")
{
    // A caller cannot supply an event or a response, even after a valid conversation.
    using var pipe = new FileStream(args[0] + ".calls", FileMode.Open, FileAccess.Write);
    pipe.Write("{\"kind\":\"tx\",\"name\":\"HoldItem\",\"parameters\":{\"item_id\":42,\"reason\":\"due\"},\"response\":{\"success\":true}}\n"u8);
}
return 0;
