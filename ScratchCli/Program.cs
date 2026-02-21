using System;
using System.CommandLine;
using System.Linq;

var type = typeof(InvocationConfiguration);
foreach (var ctor in type.GetConstructors())
{
    Console.WriteLine(ctor);
}