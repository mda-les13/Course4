using System;
using System.Linq;

class Program
{
    static void Main()
    {
        int n = int.Parse(Console.ReadLine());
        var a = Console.ReadLine().Split(' ').Select(long.Parse).ToArray();
        long best = long.MinValue, cur = 0;
        for (int i = 0; i < n; i++)
        {
            cur = Math.Max(a[i], cur + a[i]);
            best = Math.Max(best, cur);
        }
        Console.WriteLine(best);
    }
}
