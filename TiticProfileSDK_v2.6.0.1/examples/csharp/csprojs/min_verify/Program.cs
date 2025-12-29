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
            Console.WriteLine("示例：min_verify 192.168.72.188 5");
            return 2;
        }

        var ip = args[0];
        var timeoutSeconds = 5;
        if (args.Length >= 2 && int.TryParse(args[1], out var t) && t >= 0)
        {
            timeoutSeconds = t;
        }

        Console.WriteLine($"[INFO] 目标相机 IP: {ip}");
        Console.WriteLine($"[INFO] 等待超时时间: {timeoutSeconds} 秒");

        // 1) 网络基础检查
        Console.WriteLine("\n[1/4] 正在检查基础网络连通性 (Ping)...");
        TryPing(ip);

        // 2) SDK 版本检查
        Console.WriteLine("\n[2/4] 正在加载 SDK 并获取版本...");
        TryGetSdkVersion();

        // 3) SDK 客户端注册
        Console.WriteLine("\n[3/4] 正在注册 SDK 客户端 (AddClient)...");
        var clientId = SDKInterface.AddClient(ip, EPointCloudConfigOpt.UINT8TO_REAL_DATA);
        Console.WriteLine($"[INFO] ClientID: {clientId}");
        if (clientId <= 0)
        {
            Console.WriteLine("[!!!] 结论: 客户端注册失败。可能是 IP 格式错误或 SDK 内部资源耗尽。");
            return 11;
        }

        try
        {
            // 4) 详细连接握手检查
            Console.WriteLine("\n[4/4] 正在进行通道握手 (WaitConnected & GetConnectState)...");
            var connected = false;
            var waitRet = SDKInterface.WaitConnected(clientId, (byte)Math.Min(255, timeoutSeconds), ref connected);
            
            var stateCode = 0UL;
            var outConnected = false;
            var stateRet = SDKInterface.GetConnectState(clientId, ref outConnected, ref stateCode);

            Console.WriteLine("------------------------------------------------------");
            Console.WriteLine($"结果概要: WaitConnected={waitRet}, FinalConnected={outConnected}, StateCode={stateCode}");
            Console.WriteLine("------------------------------------------------------");

            AnalyzeAndPrintDiagnosis(ip, waitRet, outConnected, stateCode);

            return outConnected ? 0 : 1;
        }
        finally
        {
            SDKInterface.ClearClients();
        }
    }

    private static void AnalyzeAndPrintDiagnosis(string ip, ECallRetCode waitRet, bool connected, ulong stateCode)
    {
        Console.WriteLine("\n>>> 诊断结论推断 <<<");

        bool controlOk = (stateCode & (1UL << 0)) != 0;
        bool dataOk = (stateCode & (1UL << 1)) != 0;
        bool notifyOk = (stateCode & (1UL << 2)) != 0;

        if (connected && controlOk && dataOk)
        {
            Console.WriteLine("[✅ 成功] 相机连接完全正常。");
            Console.WriteLine("推断: 硬件、网络、防火墙均已放行。");
            return;
        }

        if (stateCode == 0)
        {
            Console.WriteLine("[❌ 严重错误] 完全无法建立任何连接。");
            Console.WriteLine($"推断: 1. 物理连接断开；2. PC 与相机 ({ip}) 不在同一网段；3. 防火墙拦截了所有流量。");
            Console.WriteLine("建议: 请运行 'route print' 检查网口，并尝试暂时关闭 Windows 防火墙测试。");
        }
        else if (controlOk && !dataOk)
        {
            Console.WriteLine("[⚠️ 部分连接] 控制通道开启，但数据通道 (UDP) 失败。");
            Console.WriteLine("推断: 1. 相机可能已被其他软件（如官方 Viewer）独占；2. 防火墙允许了 TCP 但拦截了 UDP 10062 端口。");
            Console.WriteLine("建议: 请确认任务管理器中没有其他相机相关的采集程序在运行。");
        }
        else if (!controlOk)
        {
            Console.WriteLine("[❌ 关键通道失败] 控制通道 (10061) 无法建立。");
            Console.WriteLine("推断: 传感器拒绝了连接请求。可能是端口被占用，或者传感器固件未就绪。");
        }

        Console.WriteLine("\n[各通道状态明细]");
        Console.WriteLine($"  - 控制通道 (10061/TCP): {(controlOk ? "OK" : "失败")}");
        Console.WriteLine($"  - 数据通道 (10062/UDP): {(dataOk ? "OK" : "失败")}");
        Console.WriteLine($"  - 通知通道 (10063/TCP): {(notifyOk ? "OK" : "失败")}");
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
