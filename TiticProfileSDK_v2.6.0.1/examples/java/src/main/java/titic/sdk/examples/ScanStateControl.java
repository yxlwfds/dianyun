package titic.sdk.examples;

import titic.sdk.SdkExport;
import titic.sdk.model.CmdExcNotify;
import titic.sdk.model.ConnectState;
import titic.sdk.model.SdkResult;

public class ScanStateControl {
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

        // 开始扫描
        SdkResult result = SdkExport.StartScan(clientId);
        System.out.println("Start scan return code: " + result.code + ", message: " + result.message);

        // 获取开始扫描执行结果
        CmdExcNotify notify = SdkExport.TryGetCmdExcNotifyState(clientId, SdkExport.CmdExcType.SCAN_STATE_CONTROL, 6 * 1000 * 1000);
        System.out.println("Start scan notify: " + notify.exc_result);

        System.out.println("Sleep 10 seconds ...");
        Thread.sleep(10 * 1000);

        // 结束扫描
        result = SdkExport.StopScan(clientId);
        System.out.println("Stop scan return code: " + result.code + ", message: " + result.message);

        // 获取结束扫描执行结果
        notify = SdkExport.TryGetCmdExcNotifyState(clientId, SdkExport.CmdExcType.SCAN_STATE_CONTROL, 6 * 1000 * 1000);
        System.out.println("Stop scan notify: " + notify.exc_result);

        // 移除客户端
        SdkExport.RemoveClient(clientId);
    }
}
