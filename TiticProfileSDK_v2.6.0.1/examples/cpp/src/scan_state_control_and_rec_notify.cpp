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

int main(int argc, char* argv[]) {

	using namespace titic;


	std::string sensorIpAddress{ "127.0.0.1" };
	if (argc >= 2) {
		sensorIpAddress = argv[1];
	}
	std::cout << "sensor ip address:\t" << sensorIpAddress << std::endl;
	SdkSoftControlAndDataReciveClient client{ sensorIpAddress.c_str() };

	client.init_client();

	{
		int waitSeconds{ 5 };
		std::cout << "wait client connect to server for " << waitSeconds << " seconds..." << std::endl;
		auto waitResult = client.wait_cients_connect_to_server(waitSeconds);
		std::cout << "connect state:\t" << waitResult.first << "\t connect state value:\t" << waitResult.second << std::endl << std::endl;
	}

	// 启动扫描
	client.start_scan();
	std::cout << "start_scan control" << std::endl;
	// 等待命令执行返回
	{
		std::cout << "try_get_cmd_exc_notify_state SCAN_STATE_CONTROL start" << std::endl;
		bool result = client.try_get_cmd_exc_notify_state(SdkSoftControlAndDataReciveClient::ECmdExcType::SCAN_STATE_CONTROL,
			8 * 1000 * 1000);
		std::cout << "try_get_cmd_exc_notify_state result:\t" << (result ? "true" : "false") << std::endl << std::endl;;
	}

	// 等待扫描
	std::int16_t sleepSeconds{10};
	std::cout << "sleep for " << sleepSeconds << " seconds" << std::endl << std::endl;
	std::this_thread::sleep_for(std::chrono::seconds(sleepSeconds));

	// 停止扫描
	client.stop_scan();
	std::cout << "stop_scan control" << std::endl;
	// 等待命令执行返回
	{
		std::cout << "try_get_cmd_exc_notify_state SCAN_STATE_CONTROL stop" << std::endl;
		bool result = client.try_get_cmd_exc_notify_state(SdkSoftControlAndDataReciveClient::ECmdExcType::SCAN_STATE_CONTROL,
			8 * 1000 * 1000);
		std::cout << "try_get_cmd_exc_notify_state result:\t" << (result ? "true" : "false") << std::endl;
	}

	client.unit_client();
}
