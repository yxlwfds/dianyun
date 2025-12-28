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
				Console.WriteLine("usage switch_job_control_c_sharp ip job_index");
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

			// 切换作业
			{
				uint jobIndex = uint.Parse(args[1]);				
				ECallRetCode error = SDKInterface.SwitchJobByIndex(clientId, jobIndex);
				Console.WriteLine("SwitchJobByIndex result {0}", error);
				if (error != ECallRetCode.RET_ERR_SUCCESS)
				{
					break;
				}				
			}

			// 等待作业切换完成
			{				
				bool result = false;
				// 尝试等待6s
				int waitTime = 6 * 1000 * 1000;
				ECallRetCode error = SDKInterface.TryGetCmdExcNotifyState(clientId, ECmdExcType.SWITCH_JOB,ref result, waitTime);
				Console.WriteLine("TryGetCmdExcNotifyState result {0}", result);
				if (error != ECallRetCode.RET_ERR_SUCCESS)
				{
					break;
				}
			}


			// 反初始化客户端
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
