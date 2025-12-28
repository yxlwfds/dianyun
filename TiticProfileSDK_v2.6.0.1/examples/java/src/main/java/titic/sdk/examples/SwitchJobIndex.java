package titic.sdk.examples;

import titic.sdk.SdkExport;
import titic.sdk.model.ConnectState;
import titic.sdk.model.SdkResult;
import titic.sdk.model.CmdExcNotify;

public class SwitchJobIndex {
    public static void main( String[] args ) {

        if (args.length < 2) {
            System.out.println("Missing parameters, IP address and work index are required");
            return;
        }
        String ipAddress = args[0];
        int jobIndex = Integer.parseInt(args[1]);

        // 获取版本号
        String version = SdkExport.GetVersion();
        System.out.println("version:\t" + version);

        // 初始化客户端
        int clientId = SdkExport.AddClient(ipAddress, SdkExport.EPointCloudConfigOpt.UINT8_TO_REAL_DATA);
        System.out.println("AddClient with ip address: " + ipAddress + " result client id: " + clientId);

        // 等待客户端连接
        ConnectState state = SdkExport.WaitClientConnected(clientId, 6);
        System.out.println("Wait client connect code: " + state.code + ", connect state: " + state.state);

        // 切换作业（确保创建了两个及以上的作业）
        SdkResult result = SdkExport.SwitchJobByIndex(clientId, jobIndex);
        System.out.println("Switch job to index: " + jobIndex + ", return code: " + result.code + ", message: " + result.message);

        // 获取切换作业结果
        CmdExcNotify notify = SdkExport.TryGetCmdExcNotifyState(clientId, SdkExport.CmdExcType.SWITCH_JOB, 6 * 1000 * 1000);
        System.out.println("Switch job exc notify result: " + notify.exc_result);

        // 移除客户端
        SdkExport.RemoveClient(clientId);
    }
}
