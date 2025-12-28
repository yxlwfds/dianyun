package titic.sdk.examples;

import titic.fb.*;
import titic.sdk.SdkExport;
import titic.sdk.model.ConnectState;

public class TryGetProfile
{
    public static void main( String[] args )
    {
        if(args.length < 2){
            System.out.println("Usage [ip address] [0|1]\n 0 for image and 1 for profile and 2 for point cloud!");
            return;
        }
        String ipAddress = args[0];
        String parseModel = args[1];

        // 获取版本号
        String version = SdkExport.GetVersion();
        System.out.println("version:\t" + version);

        int clientId = SdkExport.AddClient(ipAddress, SdkExport.EPointCloudConfigOpt.UINT8_TO_REAL_DATA);
        System.out.println("AddClient with ip address:\t" + ipAddress + "\t parse model:\t" + parseModel + "\t result client id:\t" + clientId);

        ConnectState state = SdkExport.WaitClientConnected(clientId, 6);
        System.out.println("code:" + state.code + ", connect state:" + state.state);

		for(int loopIndex = 0; loopIndex < 10000; ++loopIndex) {
			if (parseModel.equals("0")) {
				FrameImages frames = SdkExport.TryGetImage(clientId, 6 * 1000 * 1000);
				if (frames != null) {
					System.out.println("\tframes count :\t" + frames.framesLength());
					for (int index = 0; index < frames.framesLength(); ++index) {
						FrameImage frameImage = frames.frames(index);

						System.out.println("\t\timageWidth :\t" + frameImage.imageWidth());
						System.out.println("\t\timageHeight :\t" + frameImage.imageHeight());
						System.out.println("\t\tchannelCount :\t" + frameImage.channelCount());
					}
				}
			}
			// 获取轮廓数据并打印信息
			else if (parseModel.equals("1")) {
				FrameProfiles frames = SdkExport.TryGetProfile(clientId, 6 * 1000 * 1000);
				if (frames != null) {
					System.out.println("\tframes count :\t" + frames.framesLength());
					for (int index = 0; index < frames.framesLength(); ++index) {

						FrameProfile frameProfile = frames.frames(index);

						System.out.println("\t\tframeId :\t" + frameProfile.frameId());
						System.out.println("\t\ttimeStamp :\t" + frameProfile.timeStamp());
						System.out.println("\t\tencordStamp :\t" + frameProfile.encordStamp());
						System.out.println("\t\ttopLinesLength :\t" + frameProfile.topLinesLength());
						System.out.println("\t\tbottomLinesLength :\t" + frameProfile.bottomLinesLength());

						for (int topLineIndex = 0; topLineIndex < frameProfile.topLinesLength(); ++topLineIndex) {
							ProfileLine line = frameProfile.topLines(topLineIndex);
							System.out.println("\t\t\tisOrder :\t" + line.isOrder());
							System.out.println("\t\t\tisUniformSample :\t" + line.isUniformSample());
							System.out.println("\t\t\txSampleBegin :\t" + line.xSampleBegin());
							System.out.println("\t\t\txSampleEnd :\t" + line.xSampleEnd());
							System.out.println("\t\t\tresolution :\t" + line.resolution());
							System.out.println("\t\t\ttransX :\t" + line.transX());
							System.out.println("\t\t\ttransZ :\t" + line.transZ());
							System.out.println("\t\t\tpointsLength :\t" + line.pointsLength());
							for (int pointIndex = 0; pointIndex < line.pointsLength(); ++pointIndex) {
								VertexInfo vi = line.points(pointIndex);
								// 判断是否是无效点 -- 通过z坐标数值
								boolean isInvalidPoint = SdkExport.IsInvalidValueInProfile(vi.z());
								System.out.println("\t\t\t\t\tx :\t" + vi.x() + "\t z:\t:" + vi.z()
									+ "\t is invalid point:\t" + isInvalidPoint);
								// 只打印第一个点信息
								break;
							}
						}
					}

				}

			}
			// 获取点云数据并打印
			else if(parseModel.equals("2")){
				FramePointClouds pointClouds = SdkExport.TryGetPointCloud(clientId, 6 * 1000 * 1000);
				if(pointClouds != null){

					System.out.println("frame point cloud count :\t" + pointClouds.framesLength());
					for(int index = 0; index < pointClouds.framesLength(); ++index){

						FramePointCloud pointCloud = pointClouds.frames(index);
						System.out.println("\tframeId:\t" + pointCloud.frameId());
						System.out.println("\tuniformPointCloud:\t" + pointCloud.uniformPointCloud());
						System.out.println("\tresolutionX:\t" + pointCloud.resolutionX());
						System.out.println("\tresolutionY:\t" + pointCloud.resolutionY());
						System.out.println("\tresolutionZ:\t" + pointCloud.resolutionZ());
						System.out.println("\trows:\t" + pointCloud.rows());
						System.out.println("\tcols:\t" + pointCloud.cols());
						System.out.println("\thasBrightness:\t" + pointCloud.hasBrightness());
						System.out.println("\tsampleBeginX:\t" + pointCloud.sampleBeginX());
						System.out.println("\tsampleEndX:\t" + pointCloud.sampleEndX());
						System.out.println("\tsampleBeginY:\t" + pointCloud.sampleBeginY());
						System.out.println("\tsampleEndY:\t" + pointCloud.sampleEndY());
						System.out.println("\ttransY:\t" + pointCloud.transY());
						System.out.println("\tsampleBeginZ:\t" + pointCloud.sampleBeginZ());
						System.out.println("\tsampleEndZ:\t" + pointCloud.sampleEndZ());
						System.out.println("\tsetaX:\t" + pointCloud.setaX());
						System.out.println("\tsetaY:\t" + pointCloud.setaY());
						System.out.println("\tsetaZ:\t" + pointCloud.setaZ());
						System.out.println("\tuniformVertex16bitLength:\t" + pointCloud.uniformVertex16bitLength()) ;
						System.out.println("\tuniformVertexRealLength:\t" + pointCloud.uniformVertexRealLength()) ;
						System.out.println("\tvertexRealLength:\t" + pointCloud.vertexRealLength()) ;
						System.out.println("\tvertex16bitLength:\t" + pointCloud.vertex16bitLength()) ;
						System.out.println("\tmeshVertexWithRcRealLength:\t" + pointCloud.meshVertexWithRcRealLength()) ;
						System.out.println("\tmeshStruct:\t" + pointCloud.meshStruct());
						System.out.println("\tmeshFaceLength:\t" + pointCloud.meshFaceLength());
						System.out.println("\tbrightnessLength:\t" + pointCloud.brightnessLength());


						for(int index1 = 0; index1 < pointCloud.vertex16bitLength(); ++index1){

							Uint16PCVertexType point = pointCloud.vertex16bit(index1);

							boolean isInvalidValue = SdkExport.IsInvalidUint16ValueInPointCloud(point.z());
							System.out.println("\t\t\tpoint x:\t" + point.x() + "\t y:\t" + point.y() + "\t z:\t" + point.z()
							+ "is invalid point :\t" + isInvalidValue);

							// 只打印第一个点信息
							break;

						}

						for(int index2 = 0; index2 < pointCloud.vertexRealLength(); ++index2){

							RealPCVertexType point = pointCloud.vertexReal(index2);

							boolean isInvalidValue = SdkExport.IsInvalidFloatValueInPointCloud(point.z());
							System.out.println("\t\t\tpoint x:\t" + point.x() + "\t y:\t" + point.y() + "\t z:\t" + point.z()
								+ "is invalid point :\t" + isInvalidValue);

							// 只打印第一个点信息
							break;

						}


						for(int index3 = 0; index3 < pointCloud.meshVertexWithRcRealLength(); ++index3){

							RealPCVertexWithRCType point = pointCloud.meshVertexWithRcReal(index3);

							boolean isInvalidValue = SdkExport.IsInvalidFloatValueInPointCloud(point.z());
							System.out.println("\t\t\tpoint x:\t" + point.x() + "\t y:\t" + point.y() + "\t z:\t" + point.z()
								+ "\t row index:\t " + point.rowIndex() + "\t clos index:\t" + point.colIndex()
								+ "\tis invalid point :\t" + isInvalidValue);

							// 只打印第一个点信息
							break;

						}


						for(int index4 = 0; index4 < pointCloud.brightnessLength(); ++index4){

							int b = pointCloud.brightness(index4);

							System.out.println("\t\t\tbrightness value:\t" + b);

							// 只打印第一个点信息
							break;

						}

						for(int index5 = 0; index5 < pointCloud.uniformVertex16bitLength(); ++index5){

							int zValue = pointCloud.uniformVertex16bit(index5);
							boolean isInvalidValue = SdkExport.IsInvalidUint16ValueInPointCloud(zValue);
							System.out.println("\t\t\tuniform point z value:\t" + zValue +  "\t is invalid value:\t"
							 + isInvalidValue);

							// 只打印第一个点信息
							break;

						}


						for(int index6 = 0; index6 < pointCloud.uniformVertexRealLength(); ++index6){

							int rowIndex = (int) Math.floor((index6 * 1.0) / pointCloud.cols());
							int colIndex = index6 % pointCloud.cols();

							double zValue = pointCloud.uniformVertexReal(index6);
							double xValue = pointCloud.sampleBeginX() + colIndex * pointCloud.resolutionX();
							double yValue = pointCloud.sampleBeginY() + rowIndex * pointCloud.resolutionY();
							boolean isInvalidValue = SdkExport.IsInvalidFloatValueInPointCloud(zValue);
							System.out.println("\t\t\tuniform point z:" + zValue + "\tx:" + xValue + "\ty:" + yValue + "\tis invalid value:" + isInvalidValue);

							// 只打印第一个点信息
							break;

						}


					}

				}

			}

		}

        SdkExport.RemoveClient(clientId);
    }
}