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
#include <chrono>

void GetProfile(std::string ipAddress)
{
	using namespace titic;

	printf("sensor ip address:%s\n", ipAddress.c_str());
	SdkSoftControlAndDataReciveClient client{ ipAddress.c_str() };

	client.init_client();
	// 等待连接
	std::this_thread::sleep_for(std::chrono::seconds(5));

	uint64_t loopCount{ 0 };
	while (true) {

		// 发送命令
		client.exc_soft_trigger();
		// 等待 200ms 该值为测试值
		constexpr std::int64_t waitTime{ 200 * 1000 };
		auto result = client.try_get_prifile(waitTime);
		if (result.first) {
			printf("ip:%s, profile size:%llu\n", ipAddress.c_str(), result.second.size());
		}
		else {
			printf("ip:%s, get profile failed\n", ipAddress.c_str());
		}

		std::this_thread::sleep_for(std::chrono::milliseconds(1000));

		++loopCount;
		if (loopCount == 10) {
			break;
		}
	}

	client.unit_client();
}

int main(int argc, char* argv[]) {

	std::string sensorIpAddress01{ "127.0.0.1" }, sensorIpAddress02{ "127.0.0.1" };
	if (argc >= 3) {
		sensorIpAddress01 = argv[1];
		sensorIpAddress02 = argv[2];
	}
	
	std::thread GetProfile01(GetProfile, sensorIpAddress01);
	std::thread GetProfile02(GetProfile, sensorIpAddress02);

	if (GetProfile01.joinable()) {
		GetProfile01.join();
	}

	if (GetProfile02.joinable()) {
		GetProfile02.join();
	}

	return 0;
}
