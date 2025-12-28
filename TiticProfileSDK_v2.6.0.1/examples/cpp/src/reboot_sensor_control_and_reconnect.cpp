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

	{
		// 重启传感器
		client.reboot_sensor();
		std::cout << "reboot sensor control ..." << std::endl << std::endl;
	}

	{
		// 获取连接状态
		auto connState = client.get_connect_state();
		std::cout << "Sensor reboot, connect state:\t" << connState.first << "\t: connect state value :\t" << connState.second << std::endl << std::endl;
	}
	
	{
		// 重连到服务器
		client.reconnect_to_server();
		int waitSeconds{ 20 };
		std::cout << "wait client connect to server for " << waitSeconds << " seconds..." << std::endl;
		auto connState = client.wait_cients_connect_to_server(waitSeconds);
		std::cout << "Sensor reconnect, connect state:\t" << connState.first << "\tconnect state value :\t" << connState.second << std::endl << std::endl;
	}

	client.unit_client();
}
