using System;
using titic;

class Program
{
	static void Main(string[] args)
	{
		string version = "";
		ECallRetCode result = SDKInterface.GetVersion(ref version);
		Console.WriteLine("GetVersion result :{0}, version = {1}", result,version);
		Console.ReadKey();
	}
}

