using System;
using titic;

class Program
{
	static void Main(string[] args)
	{

		do
		{
			if (args.Length < 1)
			{
				Console.WriteLine("number of parameters is not enough");
				break;
			}

			// 初始化
			int clientId = 0;
			{
				string ipAddress = args[0];
				Console.WriteLine("run with ip address {0}", ipAddress);
				clientId = SDKInterface.AddClient(ipAddress, EPointCloudConfigOpt.UINT8TO_REAL_DATA);
				Console.WriteLine("AddClient result id: {0}", clientId);
				if (clientId <= 0)
				{
					break;
				}
			}

			// 确认是否成功连接上传感器
			{
				bool connected = false;
				ECallRetCode error = SDKInterface.WaitConnected(clientId, 5, ref connected);
				Console.WriteLine("WaitConnected result {0}", error);
				if (error != ECallRetCode.RET_ERR_SUCCESS)
				{
					break;
				}
				Console.WriteLine("Connect result {0}.", connected);
			}

			// 控制执行
			{
				ECallRetCode error = SDKInterface.RebootSensor(clientId);
				Console.WriteLine("RebootSensor result {0}", error);
				if (error != ECallRetCode.RET_ERR_SUCCESS)
				{
					break;
				}
			}

			// 获取连接状态
			{
				ulong state_code = 0;
				bool out_connected = false;
				ECallRetCode error = SDKInterface.GetConnectState(clientId, ref out_connected, ref state_code);
				Console.WriteLine("GetConnectState result:{0} state_code:{1}.", out_connected, state_code);
			}

			// 重连轮廓仪
			{
				ECallRetCode error = SDKInterface.ReconnectToServer(clientId);
				Console.WriteLine("ReconnectToServer ...");
				if (error != ECallRetCode.RET_ERR_SUCCESS)
				{
					break;
				}
				bool out_connected = false;
				error = SDKInterface.WaitConnected(clientId, 20, ref out_connected);
				Console.WriteLine("connect status:{0}", out_connected);
				if (error != ECallRetCode.RET_ERR_SUCCESS)
				{
					break;
				}
			}

			// 清空客户端
			{

				ECallRetCode error = SDKInterface.ClearClients();
				Console.WriteLine("ClearClients result: code {0}", error);

			}

		}
		while (false);

		// 窗口等待
		Console.ReadKey();
	}
}
