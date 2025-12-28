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


struct TimeGuard {

public:
	enum class ETimeUnitType : uint8_t {
		// 毫秒
		Ms,
		// 秒
		S
	};
public:
	TimeGuard(const std::string& prefix, ETimeUnitType type = ETimeUnitType::S)
		:tut_(type)
		, show_pre_fix_(prefix) {

		start_ = std::chrono::steady_clock::now();
	}
	~TimeGuard() {
		using namespace std::literals;
		const auto end = std::chrono::steady_clock::now();
		std::cout << "["
			<< show_pre_fix_
			<< "]"
			<< "\ttaks "
			<< (end - start_) / (tut_ == ETimeUnitType::S ? 1s : 1ms)
			<< (tut_ == ETimeUnitType::S ? "s" : "ms")
			<< std::endl;
	}
private:
	std::chrono::time_point<std::chrono::steady_clock> start_;
	std::string show_pre_fix_;
	ETimeUnitType tut_{ ETimeUnitType::S };
};


/// 周期调用
int main(int argc, char* argv[]) {
	using namespace titic;

	std::string sensorIpAddress{ "192.168.80.118" };
	if (argc >= 2) {
		sensorIpAddress = argv[1];
	}
	std::cout << "sensor ip address:\t" << sensorIpAddress << std::endl;
	SdkSoftControlAndDataReciveClient client{ sensorIpAddress.c_str() };

	client.init_client();


	{
		TimeGuard tg("wait_cients_connect_to_server");
		auto waitResult = client.wait_cients_connect_to_server(5);
		std::cout << "connect state:\t" << waitResult.first << "\t connect state value:\t" << waitResult.second << std::endl;
	}

	uint64_t loopCount{ 0 };
	uint64_t failedCount{ 0 };
	bool b = true;
	while (true) {

		++loopCount;
		
		// 控制命令
		 {
			std::string prefix = std::string("SetExtTrigger(") + std::to_string(b) + std::string(")");
			TimeGuard tg(prefix, TimeGuard::ETimeUnitType::Ms);
			client.SetExtTrigger(b);
		 }
		// 等待命令执行返回
		{
			TimeGuard tg("try_get_cmd_exc_notify_state EXT_TRIGGER_SETTING", TimeGuard::ETimeUnitType::Ms);
			bool result = client.try_get_cmd_exc_notify_state(SdkSoftControlAndDataReciveClient::ECmdExcType::EXT_TRIGGER_SETTING,
				10 * 1000 * 1000);
			if (!result) {
				++failedCount;
			}
		}

		b = !b;
		std::cout << "loop count:\t" << loopCount << "\t failed count:\t" << failedCount << std::endl << std::endl;
		std::this_thread::sleep_for(std::chrono::seconds(10));
	}

	client.unit_client();

}