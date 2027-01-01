IWarehouse api = new Warehouse(args[0]);
var rows = api.Query("public.list_due", args[1], args[2]);

foreach (var item in rows.EnumerateArray())
{
    var id = item.GetProperty("item_id").GetInt32();
    if (item.GetProperty("bin").ValueKind == System.Text.Json.JsonValueKind.Null)
        api.Send("HoldItem", id, "unplaced");
    else if (item.GetProperty("held").GetBoolean())
        api.Send("ReleaseItem", id, "placed");
    else
        api.Send("HoldItem", id, "due");
}
