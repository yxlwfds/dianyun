package titic.sdk.examples;

import titic.sdk.SdkExport;
import titic.sdk.model.CmdExcNotify;
import titic.sdk.model.ConnectState;
import titic.sdk.model.SdkResult;

public class SetScanRoi {
    public static void main( String[] args ) {

        if (args.length < 6) {
            System.out.println("Missing parameters, IP address and roi control information are required");
            return;
        }
        String ipAddress = args[0];
        int controlType = Integer.parseInt(args[1]);
		double rangeX = Double.parseDouble(args[2]);
		double rangeZ = Double.parseDouble(args[3]);
		double startX = Double.parseDouble(args[4]);
		double startZ = Double.parseDouble(args[5]);

        // 获取版本号
        String version = SdkExport.GetVersion();
        System.out.println("version:\t" + version);

        // 初始化客户端
        int clientId = SdkExport.AddClient(ipAddress, SdkExport.EPointCloudConfigOpt.UINT8_TO_REAL_DATA);
        System.out.println("AddClient with ip address: " + ipAddress + " result client id: " + clientId);

        // 等待客户端连接
        ConnectState state = SdkExport.WaitClientConnected(clientId, 6);
        System.out.println("Wait client connect code: " + state.code + ", connect state: " + state.state);

        // roi控制
        SdkExport.RoiControlType type = SdkExport.RoiControlType.FromValue(controlType);
        SdkResult result = SdkExport.SetScanRoi(clientId, type, rangeX, rangeZ, startX, startZ);
        System.out.println("Set scan roi return code: " + result.code + ", message: " + result.message);

        // 获取roi控制结果
        CmdExcNotify notify = SdkExport.TryGetCmdExcNotifyState(clientId, SdkExport.CmdExcType.SCAN_ROI_CONTROL, 6 * 1000 * 1000);
        System.out.println("Set scan roi notify result: " + notify.exc_result);

        // 移除客户端
        SdkExport.RemoveClient(clientId);
    }
}
