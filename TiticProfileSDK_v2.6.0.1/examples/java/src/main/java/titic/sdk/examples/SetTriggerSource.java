package titic.sdk.examples;

import titic.sdk.SdkExport;
import titic.sdk.model.CmdExcNotify;
import titic.sdk.model.ConnectState;
import titic.sdk.model.SdkResult;

public class SetTriggerSource {
    public static void main( String[] args ) {

        if (args.length < 2) {
            System.out.println("Missing parameters, IP address and trigger source are required");
            return;
        }
        String ipAddress = args[0];
        int triggerSource = Integer.parseInt(args[1]);

        // 获取版本号
        String version = SdkExport.GetVersion();
        System.out.println("version:\t" + version);

        // 初始化客户端
        int clientId = SdkExport.AddClient(ipAddress, SdkExport.EPointCloudConfigOpt.UINT8_TO_REAL_DATA);
        System.out.println("AddClient with ip address: " + ipAddress + " result client id: " + clientId);

        // 等待客户端连接
        ConnectState state = SdkExport.WaitClientConnected(clientId, 6);
        System.out.println("Wait client connect code: " + state.code + ", connect state: " + state.state);

        // 设置扫描源
        SdkExport.TriggerSource source = SdkExport.TriggerSource.FromValue(triggerSource);
        SdkResult result = SdkExport.SetTriggerSource(clientId, source);
        System.out.println("Set trigger source to : " + source + ", return code: " + result.code + ", message: " + result.message);

        // 获取设置扫描源结果
        CmdExcNotify notify = SdkExport.TryGetCmdExcNotifyState(clientId, SdkExport.CmdExcType.TRIGGER_SOURCE_SETTING, 6 * 1000 * 1000);
        System.out.println("Set trigger source to : " + source + ", notify result: " + notify.exc_result);

        // 移除客户端
        SdkExport.RemoveClient(clientId);
    }
}
