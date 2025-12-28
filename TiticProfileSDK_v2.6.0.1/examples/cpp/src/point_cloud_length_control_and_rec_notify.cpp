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
	double pc_len = 1.0f;

	if (argc >= 3) {
		sensorIpAddress = argv[1];
		pc_len = std::stod(argv[2]);
	}
	else {
		std::cout << "Usage: ./exe sensor_ip point_cloud_length " << std::endl;
		return -1;
	}

	std::cout << "sensor ip address:" << sensorIpAddress << "\t point cloud length:" << pc_len << std::endl;
	SdkSoftControlAndDataReciveClient client{ sensorIpAddress.c_str() };

	client.init_client();

	int waitSeconds{ 5 };
	std::cout << "wait client connect to server for " << waitSeconds << " seconds..." << std::endl;
	auto waitResult = client.wait_cients_connect_to_server(waitSeconds);
	std::cout << "connect state:" << waitResult.first << "\tconnect state value:" << waitResult.second << std::endl;

	// 设置点云长度
	client.SetPointCloudLength(pc_len);
	
	// 等待命令执行返回
	{
		bool result = client.try_get_cmd_exc_notify_state(SdkSoftControlAndDataReciveClient::ECmdExcType::POINT_CLOUD_LENGTH_SETTING,
			10 * 1000 * 1000);
		std::cout << "try_get_cmd_exc_notify_state result:" << (result ? "true" : "false") << std::endl;
	}

	client.unit_client();
}
