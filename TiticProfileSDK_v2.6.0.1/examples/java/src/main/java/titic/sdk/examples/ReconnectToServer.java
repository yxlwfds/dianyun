package titic.sdk.examples;

import titic.sdk.SdkExport;
import titic.sdk.model.ConnectState;
import titic.sdk.model.SdkResult;

public class ReconnectToServer {
    public static void main(String[] args) {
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

        while (!state.state) {
            // 重连到服务器
            SdkResult result = SdkExport.ReconnectToServer(clientId);
            System.out.println("Reconnect to server return code: " + state.code);

            // 等待客户端连接
            state = SdkExport.WaitClientConnected(clientId, 6);
            System.out.println("Wait client connect code: " + state.code + ", connect state: " + state.state);
        }

        // 移除客户端
        SdkExport.RemoveClient(clientId);
    }
}
