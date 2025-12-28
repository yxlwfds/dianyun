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
    /// \copydoc IControlInfoMakerInterface::make_control_info   
    virtual std::unique_ptr<titic::IControlInfoBase> make_control_info() override;
  
    /// \copydoc titic::IControlInfoMakerInterface::send_result_call_back    
    virtual void send_result_call_back(bool result) override;

	/// \copydoc titic::IControlInfoMakerInterface::make_once_control_after_connect
	virtual std::unique_ptr<titic::IControlInfoBase> make_once_control_after_connect() override;
private:
    bool play_state_{ true };
    uint64_t exc_count_{ 0 };
};


int main(int argc, char* argv[]) {
    using namespace titic;
    SdkControlClient::ControlClientOptions opts;
    opts.server_address_ = "127.0.0.1";
    opts.server_port_ = 10061;
    opts.control_cb_ = std::make_shared<ControlInfoMakeImp>();

    if (argc >= 2) {        
        opts.server_address_ = argv[1];          
    }
    if (argc >= 3) {
        opts.server_port_ = static_cast<unsigned short>(std::atoi(argv[2]));
    }

	std::cout << "sensor ip address:\t" << opts.server_address_ << std::endl;

    SdkControlClient client(opts);
    client.init_client();
    client.run_client();
    while (true){
        std::this_thread::sleep_for(std::chrono::milliseconds(6000));
        gSend.store(true);
    }
    client.unit_client();
    return 0;
}



std::unique_ptr<titic::IControlInfoBase> ControlInfoMakeImp::make_control_info() {
    std::unique_ptr<titic::PlayStateControl> ptr;
    if (gSend) {
        ++exc_count_;
        ptr = std::make_unique<titic::PlayStateControl>();
        ptr->play_ = play_state_; 
		std::cout << "make scan state:\t" << (play_state_ ? "play" : "stop") << std::endl;
        
		play_state_ = !play_state_;
        gSend.store(false);
    }    
    return  ptr;
}

std::unique_ptr<titic::IControlInfoBase> ControlInfoMakeImp::make_once_control_after_connect() {
		
	return  nullptr;
}


void ControlInfoMakeImp::send_result_call_back(bool result){
    std::cout << "send result:\t" << (result ? "true" : "false") << std::endl;
}
