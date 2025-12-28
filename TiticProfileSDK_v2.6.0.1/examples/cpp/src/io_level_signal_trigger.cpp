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
#include <atomic>
#include <thread>

std::atomic<bool> gSend{ false };

/// \class ControlInfoMakeImp	
class ControlInfoMakeImp final : public titic::IControlInfoMakerInterface {

public:   
	ControlInfoMakeImp(uint8_t channel)
		: channel_(channel) {}
    /// \copydoc IControlInfoMakerInterface::make_control_info   
    virtual std::unique_ptr<titic::IControlInfoBase> make_control_info() override;
  
    /// \copydoc titic::IControlInfoMakerInterface::send_result_call_back    
    virtual void send_result_call_back(bool result) override;

	/// \copydoc titic::make_once_control_after_connect
	virtual std::unique_ptr<titic::IControlInfoBase> make_once_control_after_connect() override;
private:
	uint8_t channel_{ 0 };
};

int main(int argc, char* argv[]) {
    using namespace titic;
    SdkControlClient::ControlClientOptions opts;
    opts.server_address_ = "127.0.0.1";
    opts.server_port_ = 10061;
    
    if (argc >= 2) {        
        opts.server_address_ = argv[1];          
    }
	uint8_t channel{ 0 };
	if (argc >= 3) {
		channel = static_cast<uint8_t>(std::atoi(argv[2]));
	}

	opts.control_cb_ = std::make_shared<ControlInfoMakeImp>(channel);

    SdkControlClient client(opts);
    client.init_client();
    client.run_client();
	{
		// 等待Control Client 连接上传感器
		std::this_thread::sleep_for(std::chrono::seconds(3));
		gSend.store(true);
		// 等待控制信息发送到传感器
		std::this_thread::sleep_for(std::chrono::seconds(2));
	}
    client.unit_client();
    return 0;
}

std::unique_ptr<titic::IControlInfoBase> ControlInfoMakeImp::make_control_info() {
    std::unique_ptr<titic::IOLevelSignalControl> ptr;
    if (gSend.load()) {        
        ptr = std::make_unique<titic::IOLevelSignalControl>();
		ptr->io_channel_ = channel_;
		gSend.store(false);
		std::cout << "make io level signal control msg, io channel: " << ptr->io_channel_ << std::endl;
    }    
    return  ptr;
}

void ControlInfoMakeImp::send_result_call_back(bool result){
    std::cout  << "send result: " << result << std::endl;
}

std::unique_ptr<titic::IControlInfoBase> ControlInfoMakeImp::make_once_control_after_connect() {
	return  nullptr;
}
