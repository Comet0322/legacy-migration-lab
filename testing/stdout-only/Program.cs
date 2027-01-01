// Regression fixture. Writes diagnostics only, never opens a Mock channel.
using System.Text.Json;
var cases = new Dictionary<string, object[]> {
    ["normal"] = [new {bin="A", due="2024-12-31T23:59:59Z", held=false, item_id=42}],
    ["empty"] = [],
    ["boundary"] = [new {bin=(string?)null, due="2025-01-01T00:00:00Z", held=false, item_id=44}],
    ["multi"] = [
        new {bin=(string?)null, due="2024-12-31T12:00:00Z", held=false, item_id=45},
        new {bin="C", due="2024-12-31T13:00:00Z", held=false, item_id=47},
        new {bin="B", due="2024-12-30T00:00:00Z", held=true, item_id=49}]
};
var case_id = args[1];
int seq = 0;
void Print(string kind, string name, object parameters, object response)
{
    Console.WriteLine(JsonSerializer.Serialize(new {case_id,sequence=++seq,kind,name,parameters,response}));
}
Print("query","public.list_due",new {batch=case_id,at_time=args[2]},cases[case_id]);
void Line(int item_id,string reason,string name="HoldItem") =>
    Print("tx",name,new {item_id,reason},new {success=true});
switch (case_id) {
    case "normal": Line(42,"due"); break;
    case "boundary": Line(44,"unplaced"); break;
    case "multi": Line(45,"unplaced"); Line(47,"due"); Line(49,"placed","ReleaseItem"); break;
}
