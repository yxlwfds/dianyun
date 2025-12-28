using System;
using titic;

class Program
{
	static void Main(string[] args)
	{

		do
		{
			if (args.Length < 2)
			{
				Console.WriteLine("usage point_cloud_length_control_c_sharp ip job_index");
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
				double pc_len = double.Parse(args[1]);				
				ECallRetCode error = SDKInterface.SetPointCloudLength(clientId, pc_len);
				Console.WriteLine("SetPointCloudLength result {0}", error);
				if (error != ECallRetCode.RET_ERR_SUCCESS)
				{
					break;
				}				
			}

			// 等待完成
			{				
				bool result = false;
				// 尝试等待10s
				int waitTime = 10 * 1000 * 1000;
				ECallRetCode error = SDKInterface.TryGetCmdExcNotifyState(clientId, ECmdExcType.POINT_CLOUD_LENGTH_SETTING,ref result, waitTime);
				Console.WriteLine("TryGetCmdExcNotifyState result {0}", result);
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
