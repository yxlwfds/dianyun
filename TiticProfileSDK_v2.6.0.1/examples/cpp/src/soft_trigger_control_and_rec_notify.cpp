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
		TimeGuard tg("wait_cients_connect_to_server");
		auto waitResult = client.wait_cients_connect_to_server(5);
		std::cout << "connect state:\t" << waitResult.first << "\t connect state value:\t" << waitResult.second << std::endl;				
	}
	
	// 等待1s确认传感器端准备就绪
	{
		TimeGuard tg("wait 3 seconds");
		std::this_thread::sleep_for(std::chrono::seconds(3));
	}


	uint64_t loopCount{ 0 };
	uint64_t totalCount{ 0 };
	uint64_t totalUnexpectCount{ 0 };
	while (loopCount < 100) {

		auto ExcSoftTrigger = [&client](uint8_t exc_count) {

			for (uint8_t index = 0; index < exc_count; ++index) {
				// 开始点云扫描帧周期
				client.exc_soft_trigger();
				// 等待命令执行返回
				{
					TimeGuard tg("try_get_cmd_exc_notify_state SOFT_CONTROL", TimeGuard::ETimeUnitType::Ms);
					bool result = client.try_get_cmd_exc_notify_state(SdkSoftControlAndDataReciveClient::ECmdExcType::SOFT_CONTROL,
						6 * 1000 * 1000);
					if (!result) {
						std::cout << "exc failed:" << std::endl;
					}					
				}
			}

		};
		
		// 执行1次软件触发
		ExcSoftTrigger(1);
	
		{
			auto ShowRecData = [&totalCount,&client,&totalUnexpectCount]()->bool {

				bool retResult{ false };
				TimeGuard tg("try_get_prifile", TimeGuard::ETimeUnitType::Ms);
				// 等待6s接收点云
				constexpr std::int64_t waitTime{ 1000 * 1000 * 6 };
				auto result = client.try_get_prifile(waitTime);
				if (result.first) {
					totalCount += result.second.size();
					std::cout << "prifile count:\t" << result.second.size() << std::endl;
					retResult = true;
					for (size_t index = 0; index < result.second.size(); ++index) {
						std::cout << "index :\t" << result.second[index]->frame_id_ << std::endl;
						// 打印有效点个数
						const auto & topLineRef = result.second[index]->top_line_.front();

						size_t validPointCount = 0;
						for (const auto& ref : topLineRef.line_) {

							if (ref.is_invalid_value(ref.z) == false) {
								++validPointCount;
							}
						}
						
						if (validPointCount < 800) {
							++totalUnexpectCount;
							std::cout << "unexpect valid point count :\t" << validPointCount << std::endl;
						}

					}
				}
				else {
					retResult = false;
				}
				return retResult;
			};		
			ShowRecData();
		}

		loopCount++;

		std::cout << "\nloop count:\t" << loopCount << "\t rec count:\t" << totalCount << "\t total unexpect count:\t"<< totalUnexpectCount << std::endl;
	}

	client.unit_client();
}
