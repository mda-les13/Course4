public class Broken
{
    public int Sum(int a, int b)
    {
        return a + b
    }

    public void Use()
    {
        var x = UnknownType.Create();
        int y = "text";
    }
}
