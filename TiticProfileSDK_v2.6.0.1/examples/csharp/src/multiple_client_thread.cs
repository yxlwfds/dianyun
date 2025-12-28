using System;
using titic;
using System.Threading;

class Program
{
	static void GetProfile(object objIp)
	{
		do
		{
			string ipAddress = (string)objIp;

			// 初始化
			int clientId = 0;
			{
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

			SDKInterface.StopScan(clientId);


			// 启动扫描
			{
				ECallRetCode error = ECallRetCode.RET_ERR_SUCCESS;
				SDKInterface.StartScan(clientId);

				{
					bool result = false;
					// 尝试等待6s
					int waitTime = 6 * 1000 * 1000;
					error = SDKInterface.TryGetCmdExcNotifyState(clientId, ECmdExcType.SCAN_STATE_CONTROL, ref result, waitTime);
					Console.WriteLine("TryGetCmdExcNotifyState result {0}", result);
					if (error != ECallRetCode.RET_ERR_SUCCESS)
					{
						break;
					}
				}

			}

			{
				ECallRetCode error = ECallRetCode.RET_ERR_SUCCESS;
				SDKInterface.SetScanFps(clientId, 200);

				{
					bool result = false;
					// 尝试等待6s
					int waitTime = 6 * 1000 * 1000;
					error = SDKInterface.TryGetCmdExcNotifyState(clientId, ECmdExcType.SCAN_FPS_SETTING, ref result, waitTime);
					Console.WriteLine("TryGetCmdExcNotifyState result {0}", result);
					if (error != ECallRetCode.RET_ERR_SUCCESS)
					{
						break;
					}
				}

			}

			{
				ECallRetCode error = ECallRetCode.RET_ERR_SUCCESS;
				SDKInterface.StartScan(clientId);

				{
					bool result = false;
					// 尝试等待6s
					int waitTime = 6 * 1000 * 1000;
					error = SDKInterface.TryGetCmdExcNotifyState(clientId, ECmdExcType.SCAN_STATE_CONTROL, ref result, waitTime);
					Console.WriteLine("TryGetCmdExcNotifyState result {0}", result);
					if (error != ECallRetCode.RET_ERR_SUCCESS)
					{
						break;
					}
				}

			}

			{
				DateTime startTime = DateTime.Now;
				TimeSpan duration = TimeSpan.FromSeconds(6);

				// 获取扫描数据
				while (DateTime.Now - startTime < duration)
				{
					titic.fb.FrameProfiles data = new titic.fb.FrameProfiles();
					ECallRetCode error = SDKInterface.TryGetProfile(clientId, 4 * 1000 * 1000, ref data);
					if (error != ECallRetCode.RET_ERR_SUCCESS)
					{
						Console.WriteLine("TryGetProfile error {0}", error);
						break;
					}

					if (data.ByteBuffer != null)
					{
#pragma warning disable CS0162 // 检测到无法访问的代码
						for (int index = 0; index < data.FramesLength; index++)
#pragma warning restore CS0162 // 检测到无法访问的代码
						{
							var frameInfo = data.Frames(index);
							{
								Console.WriteLine("frame_id:{0}, client id:{1}", frameInfo.Value.FrameId, clientId);
							}
							// 只打印第一帧数据
							break;
						}
					}
				}
			}

			{
				// 清空客户端
				ECallRetCode error = SDKInterface.ClearClients();
				Console.WriteLine("ClearClients result: code {0}", error);
			}
		}
		while (false);
	}
	static void Main(string[] args)
	{
		Thread thread1 = new Thread(GetProfile);
		Thread thread2 = new Thread(GetProfile);

		// 启动线程
		thread1.Start("192.168.80.34");
		thread2.Start("192.168.80.26");

		// 等待线程执行完成
		thread1.Join();
		thread2.Join();

		// 窗口等待
		Console.ReadKey();
	}
}
