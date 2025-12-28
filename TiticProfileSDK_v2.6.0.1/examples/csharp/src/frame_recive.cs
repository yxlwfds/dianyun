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
				Console.WriteLine("usage frame_recive_c [192.168.72.110] [0|1]");
				break;
			}

			// 0 代表接收影响数据 1 代表接收轮廓数据 2 代表接收点云数据
			int recDataType = int.Parse(args[1]);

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

			// 获取扫描数据
			{
				if (recDataType == 0)
				{
					titic.fb.FrameImages data = new titic.fb.FrameImages();
					ECallRetCode error = SDKInterface.TryGetImage(clientId, 4 * 1000 * 1000, ref data);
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
								Console.WriteLine("ImageWidth:\t{0}", frameInfo.Value.ImageWidth);
								Console.WriteLine("ImageHeight:\t{0}", frameInfo.Value.ImageHeight);
								Console.WriteLine("channel_count:\t{0}", frameInfo.Value.ChannelCount);
							}
						}
						Console.WriteLine("--------------end show frame info---------------");
					}
				}
				// 获取、解析、并打印轮廓数据
				else if (recDataType == 1)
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
				// 获取、解析并打印点云数据
				else if (recDataType == 2)
				{
					titic.fb.FramePointClouds data = new titic.fb.FramePointClouds();
					ECallRetCode error = SDKInterface.TryGetPointCloud(clientId, 10 * 1000 * 1000, ref data);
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
