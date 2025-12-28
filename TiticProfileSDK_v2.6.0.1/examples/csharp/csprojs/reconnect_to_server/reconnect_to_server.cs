using System;
using System.Threading;
using titic;

class Program
{
	static void Main(string[] args)
	{
		if (args.Length < 1)
		{
			Console.WriteLine("usage get_connect_state_c_sharp ip");
			return;
		}

		// 初始化
		int clientId = 0;
		{
			string ipAddress = args[0];
			Console.WriteLine("run with ip address {0}", ipAddress);
			clientId = SDKInterface.AddClient(ipAddress, EPointCloudConfigOpt.UINT8TO_REAL_DATA);
			Console.WriteLine("AddClient result: {0}", clientId);
		}

		// 确认是否成功连接上传感器
		{
			bool connected = false;
			ECallRetCode error = SDKInterface.WaitConnected(clientId, 5, ref connected);
			Console.WriteLine("WaitConnected result {0}", error);
			Console.WriteLine("Connect result {0}.", connected);
		}

		bool out_connected = false;
		ulong state_code = 0;
		do
		{
			/// 获取链接状态
			{
				ECallRetCode error = SDKInterface.GetConnectState(clientId, ref out_connected, ref state_code);
				Console.WriteLine("GetConnectState result {0},{1}.", out_connected, state_code);
			}

			/// 如果异常，则重连
			if (!out_connected)
			{
				ECallRetCode error = SDKInterface.ReconnectToServer(clientId);
				Console.WriteLine("ReconnectToServer...", out_connected, state_code);
			}
			else
			{
				break;
			}

			Thread.Sleep(1000);
		}
		while (true);

		// 清空客户端
		{
			ECallRetCode error = SDKInterface.ClearClients();
			Console.WriteLine("ClearClients result: code {0}", error);
		}

		// 窗口等待
		Console.ReadKey();
	}
}
