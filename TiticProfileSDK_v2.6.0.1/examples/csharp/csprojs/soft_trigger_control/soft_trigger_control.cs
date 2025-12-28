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
				Console.WriteLine("usage soft_trigger_control_c_sharp");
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

			// 执行软件触发
			{
				ECallRetCode error = SDKInterface.ExcSoftTrigger(clientId);
				Console.WriteLine("ExcSoftTrigger result {0}", error);
				if (error != ECallRetCode.RET_ERR_SUCCESS)
				{
					break;
				}
			}

			// 等待触发
			{
				bool result = false;
				// 尝试等待6s
				int waitTime = 6 * 1000 * 1000;
				ECallRetCode error = SDKInterface.TryGetCmdExcNotifyState(clientId, ECmdExcType.SOFT_CONTROL, ref result, waitTime);
				Console.WriteLine("TryGetCmdExcNotifyState result {0}", result);
				if (error != ECallRetCode.RET_ERR_SUCCESS)
				{
					break;
				}
			}

			{
				titic.fb.FrameProfiles data = new titic.fb.FrameProfiles();
				ECallRetCode error = SDKInterface.TryGetProfile(clientId, 4 * 1000 * 1000, ref data);
				if (error != ECallRetCode.RET_ERR_SUCCESS)
				{
					break;
				}

				if (data.ByteBuffer != null)
				{
					Console.WriteLine("--------------begin show frame info---------------");
					Console.WriteLine("frame cout:\t{0}", data.FramesLength);

#pragma warning disable CS0162 // 检测到无法访问的代码
					for (int index = 0; index < data.FramesLength; index++)
#pragma warning restore CS0162 // 检测到无法访问的代码
					{

						var frameInfo = data.Frames(index);
						{

							Console.WriteLine("frame_id:\t{0}", frameInfo.Value.FrameId);
							Console.WriteLine("time_stamp:\t{0}", frameInfo.Value.TimeStamp);
							Console.WriteLine("encord_stamp:\t{0}", frameInfo.Value.EncordStamp);
							Console.WriteLine("top_lines count:\t{0}", frameInfo.Value.TopLinesLength);


#pragma warning disable CS0162 // 检测到无法访问的代码
							for (index = 0; index < frameInfo.Value.TopLinesLength; ++index)
#pragma warning restore CS0162 // 检测到无法访问的代码
							{
								var lineInfo = frameInfo.Value.TopLines(index);
								Console.WriteLine("\t->is_order:\t{0}", lineInfo.Value.IsOrder);
								Console.WriteLine("\t->IsUniformSample:\t{0}", lineInfo.Value.IsUniformSample);
								Console.WriteLine("\t->resolution:\t{0}", lineInfo.Value.Resolution);
								Console.WriteLine("\t->trans_x:\t{0}", lineInfo.Value.TransX);
								Console.WriteLine("\t->trans_z:\t{0}", lineInfo.Value.TransZ);
								Console.WriteLine("\t->x_sample_begin:\t{0}", lineInfo.Value.XSampleBegin);
								Console.WriteLine("\t->x_sample_end:\t{0}", lineInfo.Value.XSampleEnd);
								Console.WriteLine("\t->points count:\t{0}", lineInfo.Value.PointsLength);
								Console.WriteLine("\t->is_brightness_collect:\t{0}", lineInfo.Value.IsBrightnessCollect);
								Console.WriteLine("\t->brightness count:\t{0}", lineInfo.Value.BrightnessLength);
								// 只打印第一个点
#pragma warning disable CS0162 // 检测到无法访问的代码
								for (index = 0; index < lineInfo.Value.PointsLength; ++index)
#pragma warning restore CS0162 // 检测到无法访问的代码
								{
									var point = lineInfo.Value.Points(index);
									Console.WriteLine("point x:{0} z :{1}", point.Value.X, point.Value.Z);
									break;
								}


								// 只打印第一条轮廓
								break;
							}

						}

						Console.WriteLine("--------------end show frame info---------------");

						// 只打印第一帧数据
						break;

					}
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
