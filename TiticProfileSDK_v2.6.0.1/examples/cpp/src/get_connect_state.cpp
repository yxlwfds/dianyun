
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

	std::string version = get_version();

	std::string sensorIpAddress{ "127.0.0.1" };
	if (argc >= 2) {
		sensorIpAddress = argv[1];
	}
	std::cout << "sensor ip address:\t" << sensorIpAddress << std::endl;
	SdkSoftControlAndDataReciveClient client{ sensorIpAddress.c_str(),
		SdkDataClient::DataClientOptions::EPointCloudConfigOpt::UINT8_TO_REAL_DATA };

	client.init_client();


	{
		TimeGuard tg("wait_cients_connect_to_server");
		auto waitResult = client.wait_cients_connect_to_server(5);
		std::cout << "connect state:\t" << waitResult.first << "\t connect state value:\t" << waitResult.second << std::endl;
	}	

	std::uint64_t loopCount{ 0 };
	while (loopCount < 10) {
		++loopCount;
		auto recData = client.try_get_prifile(0);
		auto connState = client.get_connect_state();
		std::cout << "Connect state:\t" << connState.first
			<< "\t: connect state value :\t" << connState.second
			<< "\t profile data:\t" << recData.second.size() << std::endl;
			
		std::this_thread::sleep_for(std::chrono::seconds(1));
	
	}

	client.unit_client();
	std::cout << "client destory!" << std::endl;

}

