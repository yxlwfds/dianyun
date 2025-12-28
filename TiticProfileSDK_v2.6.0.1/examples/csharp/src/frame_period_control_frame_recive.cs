using System;
using titic;
using System.Threading;

class Program
{

	static void GetAndShowPointCloudInfo(int client_id)
	{
		do
		{
			titic.fb.FramePointClouds data = new titic.fb.FramePointClouds();
			ECallRetCode error = SDKInterface.TryGetPointCloud(client_id, 4 * 1000 * 1000, ref data);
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

						Console.WriteLine("FrameId:\t{0}", frameInfo.Value.FrameId);
						Console.WriteLine("Group guid:\t{0}", frameInfo.Value.GroupInfo.Value.GroupGuid);
						Console.WriteLine("Group sequence type :\t{0}", frameInfo.Value.GroupInfo.Value.SequenceType);
						Console.WriteLine("Group sequence index:\t{0}", frameInfo.Value.GroupInfo.Value.SequenceIndex);
						Console.WriteLine("UniformPointCloud:\t{0}", frameInfo.Value.UniformPointCloud);
						Console.WriteLine("Cols:\t{0}", frameInfo.Value.Cols);
						Console.WriteLine("Rows:\t{0}", frameInfo.Value.Rows);
						Console.WriteLine("ResolutionX:\t{0}", frameInfo.Value.ResolutionX);
						Console.WriteLine("ResolutionY:\t{0}", frameInfo.Value.ResolutionY);
						Console.WriteLine("ResolutionZ:\t{0}", frameInfo.Value.ResolutionZ);
						Console.WriteLine("SampleBeginX:\t{0}", frameInfo.Value.SampleBeginX);
						Console.WriteLine("SampleEndX:\t{0}", frameInfo.Value.SampleEndX);
						Console.WriteLine("SampleBeginY:\t{0}", frameInfo.Value.SampleBeginY);
						Console.WriteLine("SampleEndY:\t{0}", frameInfo.Value.SampleEndY);
						Console.WriteLine("TransY:\t{0}", frameInfo.Value.TransY);
						Console.WriteLine("SampleBeginZ:\t{0}", frameInfo.Value.SampleBeginZ);
						Console.WriteLine("SampleEndZ:\t{0}", frameInfo.Value.SampleEndZ);
						Console.WriteLine("SetaX:\t{0}", frameInfo.Value.SetaX);
						Console.WriteLine("SetaY:\t{0}", frameInfo.Value.SetaY);
						Console.WriteLine("SetaZ:\t{0}", frameInfo.Value.SetaZ);
						Console.WriteLine("Vertex16bitLength:\t{0}", frameInfo.Value.Vertex16bitLength);
						Console.WriteLine("VertexRealLengths:\t{0}", frameInfo.Value.VertexRealLength);
						Console.WriteLine("UniformVertex16bitLength:\t{0}", frameInfo.Value.UniformVertex16bitLength);
						Console.WriteLine("UniformVertexRealLength:\t{0}", frameInfo.Value.UniformVertexRealLength);
						Console.WriteLine("HasBrightness:\t{0}", frameInfo.Value.HasBrightness);
						Console.WriteLine("BrightnessLength:\t{0}", frameInfo.Value.BrightnessLength);
						Console.WriteLine("MeshStruct:\t{0}", frameInfo.Value.MeshStruct);
						Console.WriteLine("MeshVertexRealLength:\t{0}", frameInfo.Value.MeshVertexRealLength);
						Console.WriteLine("MeshVertexWithRcRealLength:\t{0}", frameInfo.Value.MeshVertexWithRcRealLength);
						Console.WriteLine("MeshFaceLength:\t{0}", frameInfo.Value.MeshFaceLength);
						Console.WriteLine("MeshBrightnessLength:\t{0}", frameInfo.Value.MeshBrightnessLength);


						for (int vertexIndex = 0; vertexIndex < frameInfo.Value.UniformVertexRealLength; vertexIndex++)
						{

							int rowIndex = (int)Math.Floor((vertexIndex * 1.0) / frameInfo.Value.Cols);
							int colIndex = vertexIndex % frameInfo.Value.Cols;

							// 列索引
							double z = frameInfo.Value.UniformVertexReal(vertexIndex);
							double x = frameInfo.Value.SampleBeginX + colIndex * frameInfo.Value.ResolutionX;
							double y = frameInfo.Value.SampleBeginY + rowIndex * frameInfo.Value.ResolutionY;

						}

					}

					Console.WriteLine("--------------end show frame info---------------");

					// 只打印第一帧数据
					//break;

				}
			}


		} while (false);



	}

	static void Main(string[] args)
	{

		do
		{
			if (args.Length < 1)
			{
				Console.WriteLine("usage scan_state_control_c_sharp ip");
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

			// 启动扫描
			{			
				ECallRetCode error = ECallRetCode.RET_ERR_SUCCESS;				
				SDKInterface.StartScan(clientId);

				{
					bool result = false;
					// 尝试等待6s
					int waitTime = 6 * 1000 * 1000;
					error = SDKInterface.TryGetCmdExcNotifyState(clientId, ECmdExcType.SCAN_STATE_CONTROL, ref result, waitTime);
					Console.WriteLine("TryGetCmdExcNotifyState result {0} of start scan", result);
					if (error != ECallRetCode.RET_ERR_SUCCESS)
					{
						break;
					}
				}

			}

			


			// 帧周期控制
			{
				int loopIndex = 0;
				while (loopIndex < 10)
				{
					// 开始帧周期
					{
						ECallRetCode error = SDKInterface.FramePeriodStart(clientId);
						{
							bool result = false;
							// 尝试等待6s
							int waitTime = 6 * 1000 * 1000;
							error = SDKInterface.TryGetCmdExcNotifyState(clientId, ECmdExcType.CMD_FRAME_PERIOD_CONTROL, ref result, waitTime);
							Console.WriteLine("TryGetCmdExcNotifyState result {0} of period start", result);
						}

					}

					// 模拟3s扫描
					Thread.Sleep(1000 * 3);


					// 结束帧周期
					{
						ECallRetCode error = SDKInterface.FramePeriodEnd(clientId);
						{
							bool result = false;
							// 尝试等待6s
							int waitTime = 6 * 1000 * 1000;
							error = SDKInterface.TryGetCmdExcNotifyState(clientId, ECmdExcType.CMD_FRAME_PERIOD_CONTROL, ref result, waitTime);
							Console.WriteLine("TryGetCmdExcNotifyState result {0} of period end", result);
						}

					}

					// 获取并打印点云
					GetAndShowPointCloudInfo(clientId);


					++loopIndex;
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
