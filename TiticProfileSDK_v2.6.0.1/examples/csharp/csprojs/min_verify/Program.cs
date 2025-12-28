using System;
using System.Diagnostics;
using System.Net.NetworkInformation;
using System.Runtime.InteropServices;
using System.Text;
using titic;

internal static class Program
{
    private static int Main(string[] args)
    {
        AppDomain.CurrentDomain.UnhandledException += (_, e) =>
        {
            Console.Error.WriteLine("[FATAL] UnhandledException: " + e.ExceptionObject);
        };

        try
        {
            return Run(args);
        }
        catch (DllNotFoundException ex)
        {
            PrintHeader();
            Console.Error.WriteLine("[ERROR] DllNotFoundException: " + ex.Message);
            Console.Error.WriteLine(ex);
            Console.Error.WriteLine();
            Console.Error.WriteLine("可能原因/处理建议：");
            Console.Error.WriteLine("- 运行目录缺少 titic-profilometer_sdk.dll（请确认已复制到输出目录）");
            Console.Error.WriteLine("- x86/x64 位数不匹配（本项目固定 x64，确保 dll 也是 x64）");
            Console.Error.WriteLine("- 缺少 VC++ 运行库依赖（如果原生 dll 依赖 MSVC runtime）");
            return 101;
        }
        catch (BadImageFormatException ex)
        {
            PrintHeader();
            Console.Error.WriteLine("[ERROR] BadImageFormatException(常见于位数不匹配): " + ex.Message);
            Console.Error.WriteLine(ex);
            return 102;
        }
        catch (Exception ex)
        {
            PrintHeader();
            Console.Error.WriteLine("[ERROR] Exception: " + ex.Message);
            Console.Error.WriteLine(ex);
            return 100;
        }
    }

    private static int Run(string[] args)
    {
        PrintHeader();

        if (args.Length < 1)
        {
            Console.WriteLine("用法：min_verify <sensor_ip> [timeoutSeconds=5]");
            Console.WriteLine("示例：min_verify 192.168.1.10 5");
            return 2;
        }

        var ip = args[0];
        var timeoutSeconds = 5;
        if (args.Length >= 2 && int.TryParse(args[1], out var t) && t >= 0)
        {
            timeoutSeconds = t;
        }

        Console.WriteLine($"[INFO] sensor_ip={ip}, timeoutSeconds={timeoutSeconds}");

        // 1) 可选：先 ping 一下，帮助定位网络层问题（ping 失败不代表 SDK 一定失败）
        TryPing(ip);

        // 2) SDK 版本
        TryGetSdkVersion();

        // 3) AddClient
        var clientId = SDKInterface.AddClient(ip, EPointCloudConfigOpt.UINT8TO_REAL_DATA);
        Console.WriteLine($"[INFO] AddClient => clientId={clientId}");
        if (clientId <= 0)
        {
            Console.Error.WriteLine("[ERROR] AddClient 失败：clientId<=0。请确认 IP 是否正确、设备是否在线、端口/防火墙是否放行。 ");
            return 11;
        }

        try
        {
            // 4) WaitConnected
            var connected = false;
            var waitRet = SDKInterface.WaitConnected(clientId, (byte)Math.Min(255, timeoutSeconds), ref connected);
            Console.WriteLine($"[INFO] WaitConnected => ret={waitRet}, connected={connected}");
            if (waitRet != ECallRetCode.RET_ERR_SUCCESS)
            {
                Console.Error.WriteLine("[ERROR] WaitConnected 返回非成功。下面尝试读取更详细的 connect_state/state_code...");
            }

            // 5) GetConnectState（输出 state_code 位图）
            var stateCode = 0UL;
            var outConnected = false;
            var stateRet = SDKInterface.GetConnectState(clientId, ref outConnected, ref stateCode);
            Console.WriteLine($"[INFO] GetConnectState => ret={stateRet}, connected={outConnected}, state_code={stateCode} ({DecodeStateCode(stateCode)})");

            // 6) 最小判定
            if (stateRet != ECallRetCode.RET_ERR_SUCCESS)
            {
                Console.Error.WriteLine("[FAIL] GetConnectState 调用失败。");
                return 21;
            }

            if (!outConnected)
            {
                Console.Error.WriteLine("[FAIL] 设备未处于已连接状态（connected=false）。");
                Console.Error.WriteLine("建议排查：");
                Console.Error.WriteLine("- PC 与传感器是否同网段/能互 ping");
                Console.Error.WriteLine("- 防火墙是否拦截 10061/10062/10063");
                Console.Error.WriteLine("- 传感器是否被其他客户端占用");
                return 22;
            }

            Console.WriteLine("[PASS] 最小连接验证通过。你可以继续做 start_scan + TryGetProfile/PointCloud 的功能验证。");
            return 0;
        }
        finally
        {
            // 7) 清理
            var clearRet = SDKInterface.ClearClients();
            Console.WriteLine($"[INFO] ClearClients => ret={clearRet}");
        }
    }

    private static void PrintHeader()
    {
        Console.WriteLine("================ Titic SDK Min Verify ================");
        Console.WriteLine($"[ENV] OS: {RuntimeInformation.OSDescription}");
        Console.WriteLine($"[ENV] Arch: {RuntimeInformation.ProcessArchitecture}");
        Console.WriteLine($"[ENV] Framework: {RuntimeInformation.FrameworkDescription}");
        Console.WriteLine($"[ENV] Process: {Environment.ProcessPath}");
        Console.WriteLine($"[ENV] WorkDir: {Environment.CurrentDirectory}");
        Console.WriteLine("======================================================");
    }

    private static void TryPing(string ip)
    {
        try
        {
            using var ping = new Ping();
            var reply = ping.Send(ip, 1000);
            if (reply == null)
            {
                Console.WriteLine("[INFO] Ping => no reply object");
                return;
            }
            Console.WriteLine($"[INFO] Ping => status={reply.Status}, time={reply.RoundtripTime}ms");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[WARN] Ping 异常：{ex.GetType().Name}: {ex.Message}");
        }
    }

    private static void TryGetSdkVersion()
    {
        try
        {
            var version = string.Empty;
            var ret = SDKInterface.GetVersion(ref version);
            Console.WriteLine($"[INFO] SDKInterface.GetVersion => ret={ret}, version='{version}'");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"[WARN] GetVersion 异常：{ex.GetType().Name}: {ex.Message}");
        }
    }

    private static string DecodeStateCode(ulong code)
    {
        // 参考 include/SdkExport.h: 
        // 控制通道 1<<0, 数据通道 1<<1, 通告通道 1<<2
        var sb = new StringBuilder();
        if ((code & (1UL << 0)) != 0) sb.Append("CONTROL ");
        if ((code & (1UL << 1)) != 0) sb.Append("DATA ");
        if ((code & (1UL << 2)) != 0) sb.Append("NOTIFY ");
        if (sb.Length == 0) sb.Append("NONE");
        return sb.ToString().Trim();
    }
}
