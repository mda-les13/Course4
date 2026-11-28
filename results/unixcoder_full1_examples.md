# Примеры наибольших ошибок UniXcoder, запуск `full1`, часть test

Отобраны решения не длиннее 250 токенов (помещаются в модель целиком).

## correctness: s281161037 — метка 0.0, предсказание 10.0

Вердикт Compile Error; задача p02407; 156 токенов; метки: correctness 0.0, complexity 10.0, style 8.7, reliability 10.0; предсказания: correctness 10.0, complexity 10.0, style 9.8, reliability 10.0

```csharp
using System;
using System.Collections.Generic;

namespace ConsoleApp_ITP1_6_A
{
    class Program
    {
        static void Main(string[] args)
        {
            var n = Int32.Parse(Console.ReadLine());
            string[] input = Console.ReadLine().Split(' ');
            var output = new List<string>();

            for(int i = n - 1; i >= 0; i--)
            {
                output.Add(input[i]);
            }
            var separator = " ";
            var result = String.Join(separator, output);
            Console.WriteLine(result);
        }

    }
}
```

## correctness: s540732864 — метка 0.0, предсказание 10.0

Вердикт Compile Error; задача p02407; 148 токенов; метки: correctness 0.0, complexity 10.0, style 8.6, reliability 10.0; предсказания: correctness 10.0, complexity 10.0, style 9.7, reliability 10.0

```csharp
using System;
using System.Collections.Generic;

namespace ConsoleApp_ITP1_6_A
{
    class Program
    {
        static void Main(string[] args)
        {
            var n = Int32.Parse(Console.ReadLine());
            string[] input = Console.ReadLine().Split(' ');
            var output = new List<string>();

            for(int i = n - 1; i >= 0; i--)
            {
                output.Add(input[i]);
            }
            var result = String.Join(" ", output);
            Console.WriteLine(result);
        }

    }
}
```

## correctness: s638262206 — метка 0.0, предсказание 10.0

Вердикт Compile Error; задача p02407; 156 токенов; метки: correctness 0.0, complexity 10.0, style 8.7, reliability 10.0; предсказания: correctness 10.0, complexity 10.0, style 9.8, reliability 10.0

```csharp
using System;
using System.Collections.Generic;

namespace ConsoleApp_ITP1_6_A
{
    class Program
    {
        static void Main(string[] args)
        {
            var n = Int32.Parse(Console.ReadLine());
            string[] input = Console.ReadLine().Split(' ');
            var output = new List<string>();

            for(int i = n - 1; i >= 0; i--)
            {
                output.Add(input[i]);
            }
            var separator = " ";
            var result = String.Join(separator, output);
            Console.WriteLine(result);
        }

    }
}
```

## complexity: s754481282 — метка 10.0, предсказание 8.4

Вердикт Compile Error; задача p03705; 3 токенов; метки: correctness 0.0, complexity 10.0, style 10.0; предсказания: correctness 0.0, complexity 8.4, style 10.0

```csharp
1 3 3
```

## complexity: s591362903 — метка 8.7, предсказание 10.0

Вердикт Wrong Answer; задача p03042; 204 токенов; метки: correctness 2.0, complexity 8.7, style 2.5, reliability 10.0; предсказания: correctness 6.6, complexity 10.0, style 3.1, reliability 9.8

```csharp
using System ;

namespace Program{
  class Program{
   static void Main(string []args){
    string S  = Console.ReadLine() ;
    
    int left = int.Parse( "" + S[0] + S[1]) ;
    int right = int.Parse( "" + S[2] + S[3] ) ;
    
    string result = "" ;
    if( left > 0 && left <= 12 && right > 0 && right <= 12){
       result = "AMBIGUOUS" ;
    }else if( left > 12 && right > 0 && right <= 12){
       result = "YYMM" ;
    }else if( left > 0 && left <= 12 && right > 12){
       result = "MMYY" ;
    }else{
       result = "NA" ;
    }
     
    Console.WriteLine( result ) ;
   }
  }
}
```

## complexity: s366100485 — метка 8.3, предсказание 9.6

Вердикт Time Limit Exceeded; задача p03835; 232 токенов; метки: correctness 4.0, complexity 8.3, style 8.2, reliability 10.0; предсказания: correctness 5.0, complexity 9.6, style 7.6, reliability 10.0

```csharp
// 計算量を考えるとbestではないが簡単に思いつく方法
using System;

class SumOfThreeIntegers{
    static void Main() {
        string input = Console.ReadLine();

        int max_value = int.Parse(input.Split(' ')[0]);
        int sum_value = int.Parse(input.Split(' ')[1]);

        // max_value以下の３つの自然数を合計して、sum_valueとピッタリになる値は何通りあるか？
        int count = 0;
        for (int x = 0; x <= max_value; x++)
            for (int y = 0; y <= max_value; y++)
                for (int z = 0; z <= max_value; z++)
                    if (x + y + z == sum_value) count++;

        Console.WriteLine(count);
    }
}
```

## style: s050859357 — метка 4.2, предсказание 9.3

Вердикт Accepted; задача p00095; 125 токенов; метки: correctness 10.0, complexity 10.0, style 4.2, reliability 10.0; предсказания: correctness 7.7, complexity 10.0, style 9.3, reliability 10.0

```csharp
using System;
using System.Linq;

namespace Aizu
{
    class OnlineJudge
    {
        static void Main()
        {
            Console.WriteLine(string.Join(" ", Enumerable.Range(0, int.Parse(Console.ReadLine())).Select(p => Console.ReadLine().Trim().Split(' ').Select(i => int.Parse(i)).ToArray()).OrderByDescending(p => p[1]).ThenBy(p => p[0]).ToArray()[0].Select(p => p.ToString()).ToArray()));
        }
    }
}
```

## style: s744100593 — метка 4.5, предсказание 9.3

Вердикт Runtime Error; задача p00095; 123 токенов; метки: correctness 1.0, complexity 10.0, style 4.5, reliability 10.0; предсказания: correctness 7.8, complexity 10.0, style 9.3, reliability 10.0

```csharp
using System;
using System.Linq;

namespace Aizu
{
    class OnlineJudge
    {
        static void Main()
        {
            Console.WriteLine(string.Join(" ", Enumerable.Range(0, int.Parse(Console.ReadLine())).Select(p => Console.ReadLine().Split(' ').Select(i => int.Parse(i)).ToArray()).OrderByDescending(p => p[1]).ThenBy(p => p[0]).ToArray()[0].Select(p => p.ToString()).ToArray()));
        }
    }
}
```

## style: s579365265 — метка 3.0, предсказание 7.6

Вердикт Compile Error; задача p03433; 97 токенов; метки: correctness 0.0, complexity 10.0, style 3.0; предсказания: correctness 4.7, complexity 10.0, style 7.6

```csharp
using system;
class Coins {
    static void main {
        int input, N, A;
        string[] str = Console.ReadLine().Split("n\");
        N = int.Parse(str[0]);
        A = int.Parse(str[1]);
        d = N % 500;
        if (d - A <= 0){
          Console.Write("Yes");
        }
    }
}
```

## reliability: s244130111 — метка 0.0, предсказание 9.8

Вердикт WA: Presentation Error; задача p02407; 142 токенов; метки: correctness 8.0, complexity 10.0, style 9.1, reliability 0.0; предсказания: correctness 7.9, complexity 10.0, style 9.9, reliability 9.8

```csharp
using System;

namespace AOJ
{
    class Program
    {
        static void Main(string[] args)
        {

            var read = Console.ReadLine();
            read = Console.ReadLine();
            var temp_string = read.Split(' ');
            string ans = "";

            Array.Reverse(temp_string);

            foreach (string i in temp_string)
            {
                ans += i+" ";
            }
            ans.TrimStart(' ');
            ans.TrimEnd(' ');
            ans.TrimEnd(' ');
            Console.WriteLine(ans);
        }
    }
}
```

## reliability: s662933890 — метка 0.0, предсказание 9.7

Вердикт Accepted; задача p02399; 112 токенов; метки: correctness 10.0, complexity 10.0, style 4.1, reliability 0.0; предсказания: correctness 4.8, complexity 10.0, style 4.9, reliability 9.7

```csharp
using System;
using System.Linq;

class PG{
    static void Main(string[] args){
        int[] nums=Console.ReadLine().Split(' ').Select(int.Parse).ToArray();
        int a,b,c,n;
        n=0;
        a=nums[0];
        b=nums[1];
        Console.WriteLine("{0} {1} {2}",a/b,a%b,(decimal)a/b);
    }
}
```

## reliability: s096570289 — метка 0.0, предсказание 9.6

Вердикт WA: Presentation Error; задача p02407; 142 токенов; метки: correctness 8.0, complexity 10.0, style 9.1, reliability 0.0; предсказания: correctness 7.3, complexity 10.0, style 9.8, reliability 9.6

```csharp
using System;

namespace AOJ
{
    class Program
    {
        static void Main(string[] args)
        {

            var read = Console.ReadLine();
            read = Console.ReadLine();
            var temp_string = read.Split(' ');
            string ans = "";

            Array.Reverse(temp_string);

            foreach (string i in temp_string)
            {
                ans += i+" ";
            }
            ans.TrimStart(' ');
            ans.TrimEnd(' ');
            ans.TrimEnd(' ');
            Console.Write(ans);
        }
    }
}
```
