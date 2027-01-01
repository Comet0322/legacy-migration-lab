using System.Text.Json;
using System.Text;

public interface IWarehouse
{
    JsonElement Query(string name, string batch, string atTime);
    bool Send(string name, int itemId, string reason);
}

public sealed class Warehouse(string path) : IWarehouse
{
    private static readonly object Sync = new();

    private JsonElement Call(string kind, string name, object parameters)
    {
        lock (Sync)
        {
            using var calls = new FileStream(path + ".calls", FileMode.Open, FileAccess.Write, FileShare.ReadWrite);
            byte[] request = Encoding.UTF8.GetBytes(JsonSerializer.Serialize(new { kind, name, parameters }) + "\n");
            calls.Write(request);
            calls.Flush();
            using var replies = new StreamReader(path + ".replies");
            var response = JsonSerializer.Deserialize<JsonElement>(replies.ReadLine() ?? throw new EndOfStreamException());
            if (response.TryGetProperty("error", out var error))
                throw new InvalidOperationException(error.GetString());
            return response.GetProperty("result");
        }
    }

    public JsonElement Query(string name, string batch, string atTime) =>
        Call("query", name, new { batch, at_time = atTime });

    public bool Send(string name, int itemId, string reason) =>
        Call("tx", name, new { item_id = itemId, reason }).GetProperty("success").GetBoolean();
}
