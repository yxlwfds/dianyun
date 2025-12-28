package titic.sdk.examples;

import titic.fb.*;
import titic.sdk.SdkExport;
import titic.sdk.model.CmdExcNotify;
import titic.sdk.model.ConnectState;
import titic.sdk.model.SdkResult;

public class ExcSoftTrigger {
    public static void main( String[] args ) {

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

        if (state.state) {
            // 开始扫描
            SdkResult result = SdkExport.StartScan(clientId);
            System.out.println("Start scan return code: " + result.code + ", message: " + result.message);

            // 获取开始扫描执行结果
            CmdExcNotify notify = SdkExport.TryGetCmdExcNotifyState(clientId, SdkExport.CmdExcType.SCAN_STATE_CONTROL, 6 * 1000 * 1000);
            System.out.println("Start scan notify: " + notify.exc_result);

            // 设置为轮廓模式
            result = SdkExport.SetScanMode(clientId, SdkExport.ScanMode.PROFILE);
            System.out.println("Set scan mode to PROFILE, return code: " + result.code + ", message: " + result.message);

            notify = SdkExport.TryGetCmdExcNotifyState(clientId, SdkExport.CmdExcType.SCAN_MODE_SETTING, 6 * 1000 * 1000);
            System.out.println("Set scan mode to PROFILE notify: " + notify.exc_result);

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

            // 结束扫描
            result = SdkExport.StopScan(clientId);
            System.out.println("Stop scan return code: " + result.code + ", message: " + result.message);

            // 获取结束扫描执行结果
            notify = SdkExport.TryGetCmdExcNotifyState(clientId, SdkExport.CmdExcType.SCAN_STATE_CONTROL, 6 * 1000 * 1000);
            System.out.println("Stop scan notify: " + notify.exc_result);
        }

        // 移除客户端
        SdkExport.RemoveClient(clientId);
    }
}
