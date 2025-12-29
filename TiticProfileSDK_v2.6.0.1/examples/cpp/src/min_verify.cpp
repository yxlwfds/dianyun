#include <iostream>
#include <string>
#include <windows.h>
#include "SdkExport.h"

// 简单翻译错误码
const char* get_error_name(titic::ECallRetCode code) {
    switch (code) {
        case titic::RET_ERR_SUCCESS: return "RET_ERR_SUCCESS";
        case titic::RET_ERR_ERROR: return "RET_ERR_ERROR";
        case titic::RET_ERR_INVALID_PARAMETER: return "RET_ERR_INVALID_PARAMETER";
        case titic::RET_ERR_BUFFER_TOO_SMALL: return "RET_ERR_BUFFER_TOO_SMALL";
        case titic::RET_ERR_CLIENT_NOT_FOUND: return "RET_ERR_CLIENT_NOT_FOUND";
        default: return "UNKNOWN_ERROR";
    }
}

int main(int argc, char* argv[]) {
    if (argc < 2) {
        std::cout << "Usage: min_verify_cpp.exe [IP_ADDRESS]" << std::endl;
        std::cout << "Example: min_verify_cpp.exe 192.168.72.188" << std::endl;
        return -1;
    }

    const char* ip = argv[1];
    uint16_t control_port = 10061;
    uint16_t data_port = 10062;
    uint16_t notify_port = 10063;

    std::cout << "--- Titic SDK C++ Minimal Verify ---" << std::endl;
    std::cout << "Target IP: " << ip << std::endl;
    std::cout << "Ports: Control=" << control_port << ", Data=" << data_port << ", Notify=" << notify_port << std::endl;

    // 1. Add Client
    int client_id = titic::add_client(ip, titic::EPointCloudConfigOpt::UINT8_TO_REAL_DATA, control_port, data_port, notify_port);
    std::cout << "[Step 1] add_client result: " << client_id << std::endl;

    if (client_id <= 0) {
        std::cerr << "Failed to add client. Check if IP format is correct." << std::endl;
        return -1;
    }

    // 2. Wait Connected
    uint8_t connected = 0;
    uint8_t wait_seconds = 5;
    std::cout << "[Step 2] Waiting for connection (" << (int)wait_seconds << "s)..." << std::endl;
    titic::ECallRetCode ret = titic::wait_connected(client_id, wait_seconds, &connected);
    
    std::cout << "WaitConnected RetCode: " << get_error_name(ret) << " (" << (int)ret << ")" << std::endl;
    std::cout << "Connected Status: " << (connected == 1 ? "CONNECTED" : "DISCONNECTED") << std::endl;

    // 3. Detailed State Code
    uint8_t final_conn = 0;
    uint64_t state_code = 0;
    titic::get_connect_state_by_id(client_id, &final_conn, &state_code);

    std::cout << "[Step 3] Detailed State:" << std::endl;
    std::cout << "  - Final Connected: " << (int)final_conn << std::endl;
    std::cout << "  - State Code: " << state_code << std::endl;
    std::cout << "  - Control Channel: " << (state_code & (1ULL << 0) ? "OK" : "FAILED") << std::endl;
    std::cout << "  - Data Channel:    " << (state_code & (1ULL << 1) ? "OK" : "FAILED") << std::endl;
    std::cout << "  - Notify Channel:  " << (state_code & (1ULL << 2) ? "OK" : "FAILED") << std::endl;

    // Cleanup
    titic::clear_clients();
    std::cout << "Verification finished." << std::endl;

    return 0;
}
