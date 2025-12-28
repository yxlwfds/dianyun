package titic.sdk.examples;

import titic.fb.*;
import titic.sdk.SdkExport;
import titic.sdk.model.CmdExcNotify;
import titic.sdk.model.ConnectState;
import titic.sdk.model.SdkResult;

public class FramePeriodControl {
    public static void GetAndShowPointCloud(int clientId) {
        while (true) {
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

                        double zValue = pointCloud.uniformVertexReal(index6);
                        boolean isInvalidValue = SdkExport.IsInvalidFloatValueInPointCloud(zValue);
                        System.out.println("\t\t\tuniform point z value:\t" + zValue +  "\t is invalid value:\t"
                                + isInvalidValue);

                        // 只打印第一个点信息
                        break;

                    }

                }
                break;
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        if (args.length < 1) {
            System.out.println("Missing parameter, IP address is required");
            return;
        }
        String ipAddress = args[0];

        // 获取版本号
        String version = SdkExport.GetVersion();
        System.out.println("version:\t" + version);

        // 初始化客户端
        int clientId = SdkExport.AddClient(ipAddress, SdkExport.EPointCloudConfigOpt.UINT8_TO_REAL_DATA);
        System.out.println("AddClient with ip address: " + ipAddress + " result client id: " + clientId);

        // 等待客户端连接
        ConnectState state = SdkExport.WaitClientConnected(clientId, 6);
        System.out.println("Wait client connect code: " + state.code + ", connect state: " + state.state);

        // 设置为点云模式
        SdkResult result = SdkExport.SetScanMode(clientId, SdkExport.ScanMode.POINT_CLOUD);
        System.out.println("Set scan mode to POINT_CLOUD, return code: " + result.code + ", message: " + result.message);

        CmdExcNotify notify = SdkExport.TryGetCmdExcNotifyState(clientId, SdkExport.CmdExcType.SCAN_MODE_SETTING, 6 * 1000 * 1000);
        System.out.println("Set scan mode notify: " + notify.exc_result);

        // 开始扫描
        result = SdkExport.StartScan(clientId);
        System.out.println("Start scan return code: " + result.code + ", message: " + result.message);

        notify = SdkExport.TryGetCmdExcNotifyState(clientId, SdkExport.CmdExcType.SCAN_STATE_CONTROL, 6 * 1000 * 1000);
        System.out.println("Start scan notify: " + notify.exc_result);

        if (notify.exc_result)
        {
            // 帧周期开始
            result = SdkExport.FramePeriodStart(clientId);
            System.out.println("FramePeriodStart return code: " + result.code + ", message: " + result.message);

            // 获取帧周期开始执行结果
            notify = SdkExport.TryGetCmdExcNotifyState(clientId, SdkExport.CmdExcType.CMD_FRAME_PERIOD_CONTROL, 6 * 1000 * 1000);
            System.out.println("FramePeriodStart notify: " + notify.exc_result);

            Thread.sleep(30 * 1000);

            // 帧周期结束
            result = SdkExport.FramePeriodStop(clientId);
            System.out.println("FramePeriodStop return code: " + result.code + ", message: " + result.message);

            // 获取帧周期结束执行结果
            notify = SdkExport.TryGetCmdExcNotifyState(clientId, SdkExport.CmdExcType.CMD_FRAME_PERIOD_CONTROL, 6 * 1000 * 1000);
            System.out.println("FramePeriodStop notify: " + notify.exc_result);

            // 获取并打印点云信息
            GetAndShowPointCloud(clientId);
        }

        // 移除客户端
        SdkExport.RemoveClient(clientId);
    }
}
