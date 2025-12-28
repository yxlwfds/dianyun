// MIT License
//
// Copyright (c) 2022 titic
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in
// all copies or substantial portions of the Software.
//
// Author(s): titic

#include <SdkExport.h>
#include <iostream>
#include <thread>
#include <cassert>
#include <chrono>

/// 根据命令参数设置传感器点云长度
int main(int argc, char* argv[]) {
	using namespace titic;

	std::string sensorIpAddress{ "127.0.0.1" };
	uint8_t laser_state = 0;

	if (argc >= 2) {
		sensorIpAddress = argv[1];
	}
	if (argc >= 3) {
		laser_state = static_cast<uint32_t>(std::stoi(argv[2]));
	}

	std::cout << "sensor ip address: " << sensorIpAddress << ", laser state: " << static_cast<unsigned int>(laser_state) << std::endl;
	SdkSoftControlAndDataReciveClient client{ sensorIpAddress.c_str() };

	client.init_client();

	int waitSeconds{ 5 };
	std::cout << "wait client connect to server for " << waitSeconds << " seconds..." << std::endl;
	auto waitResult = client.wait_cients_connect_to_server(waitSeconds);
	std::cout << "connect state: " << waitResult.first << ", connect state value: " << waitResult.second << std::endl;

	// 设置激光器状态
	client.SetLaserState(laser_state);
	std::cout << "Set laser state: " << static_cast<unsigned int>(laser_state) << std::endl;
	
	// 等待命令执行返回
	{
		bool result = client.try_get_cmd_exc_notify_state(SdkSoftControlAndDataReciveClient::ECmdExcType::LASER_STATE, 10 * 1000 * 1000);
		std::cout << "try_get_cmd_exc_notify_state result: " << (result ? "true" : "false") << std::endl;
	}

	client.unit_client();
}
